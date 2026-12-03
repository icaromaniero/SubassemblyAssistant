"""Benchmark graph read, path analysis and layout on flat synthetic DAGs."""
import argparse
from hashlib import sha256
import json
import platform
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]

from pkt_engine.flow_analysis import analyze_native_availability
from pkt_engine.flow_graph import read_graph
from pkt_engine.flow_layout import inspect_layout, organize_flowchart
from tests.flow_layout_samples import CHART, progressive


def timed(operation, samples, name):
    begin = perf_counter()
    result = operation()
    samples[name].append(perf_counter()-begin)
    return result


def benchmark(count, repeats):
    data = progressive(count, spread=True)
    samples = {name:[] for name in ('read_graph','path_analysis','layout')}
    hashes = set()
    for _ in range(repeats):
        graph = timed(lambda: read_graph(data, CHART), samples, 'read_graph')
        availability = timed(lambda: analyze_native_availability(data, CHART), samples, 'path_analysis')
        result = timed(lambda: organize_flowchart(data, CHART), samples, 'layout')
        hashes.add(sha256(result).hexdigest())
    checked = read_graph(result, CHART)
    if (len(hashes) != 1 or graph.diagnostics or availability or graph.edges != checked.edges
            or inspect_layout(result, CHART).diagnostics or organize_flowchart(result, CHART) != result):
        raise RuntimeError(f'Invalid benchmark result for {count} decisions')
    return {'decisions':count,'nodes':len(graph.nodes),'edges':len(graph.edges),'repetitions':repeats,
            'seconds_median':{name:round(median(values),6) for name,values in samples.items()},
            'seconds_samples':{name:[round(value,6) for value in values] for name,values in samples.items()},
            'layout_sha256':next(iter(hashes)), 'orthogonal_collision_free':True, 'idempotent':True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=3, choices=range(1,11))
    args = parser.parse_args()
    print(json.dumps({'schema_version':1, 'python':platform.python_version(),'platform':platform.platform(),
                      'scenarios':[benchmark(n,args.repeats) for n in (30,100,300)]},indent=2))


if __name__ == '__main__':
    main()
