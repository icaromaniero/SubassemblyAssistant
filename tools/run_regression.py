"""Run the two test suites and publish a JSON regression summary."""
import argparse
from io import StringIO
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]


def run(start, top_level=None):
    began = perf_counter()
    suite = unittest.defaultTestLoader.discover(str(start), top_level_dir=top_level)
    output = StringIO()
    result = unittest.TextTestRunner(stream=output).run(suite)
    print(output.getvalue(), end='', file=sys.stderr)
    return {'seconds': round(perf_counter()-began,3), 'run':result.testsRun,
            'passed':result.testsRun-len(result.skipped)-len(result.failures)-len(result.errors)
                     -len(result.expectedFailures)-len(result.unexpectedSuccesses),
            'skipped':[{'test':test.id(),'reason':reason} for test,reason in result.skipped],
            'failures':[test.id() for test,_ in result.failures],
            'errors':[test.id() for test,_ in result.errors],
            'expected_failures':[test.id() for test,_ in result.expectedFailures],
            'unexpected_successes':[test.id() for test in result.unexpectedSuccesses],
            'successful':result.wasSuccessful()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-all', action='store_true', help='Fail if a fixture-dependent test is skipped')
    args = parser.parse_args()
    units = run(ROOT/'tests', str(ROOT))
    # Reset the loader discovery context for the integration-only directory.
    unittest.defaultTestLoader = unittest.TestLoader()
    integration = run(ROOT/'tests/integration')
    available_passed = units['successful'] and integration['successful']
    complete = available_passed and not units['skipped'] and not integration['skipped']
    print(json.dumps({'schema_version':1, 'python':platform.python_version(),'platform':platform.platform(),
                      'unit':units,'integration':integration,'available_passed':available_passed,
                      'complete':complete}, indent=2))
    return 0 if (complete if args.require_all else available_passed) else 1


if __name__ == '__main__':
    sys.exit(main())
