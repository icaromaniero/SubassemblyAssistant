"""Audit the exact validated Solo Reforçado base without making changes."""
import argparse
import json
from pathlib import Path

from sprint04_evidence import audit_solo
from pkt_engine.errors import EngineError
from pkt_engine.package import Package
from pkt_engine.xml_index import XmlDocument, local

SYMBOLS = ('DistanciaPlataforma', 'CodigoP99', 'P500', 'P72', 'P501', 'BaseMuro', 'InicioEmbutimento')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    try:
        result = audit_solo(args.input)
        pkg = Package.read(args.input)
        found = {symbol: [] for symbol in SYMBOLS}
        for member, data in pkg.entries.items():
            if not member.lower().endswith('.xaml'):
                continue
            for node in XmlDocument(data).nodes:
                for attr, value in node.attributes.items():
                    for symbol in SYMBOLS:
                        if value.casefold() == symbol.casefold() or local(attr).endswith('.'+symbol):
                            found[symbol].append({'member': member, 'path': node.path, 'type': local(node.tag),
                                                  'attribute': attr, 'value': value})
        result['explicit_anchors'] = found
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (EngineError, ValueError) as exc:
        parser.exit(2, f'{exc}\n')


if __name__ == '__main__':
    main()
