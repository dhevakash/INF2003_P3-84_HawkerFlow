"""Offline coverage and export checks; no application imports or database access."""
import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    inventory = json.loads((ROOT/'database/documentation/schema_inventory.json').read_text())
    dot = (ROOT/'docs/diagrams/relational-erd.dot').read_text()
    mermaid = (ROOT/'database/er_diagram.mmd').read_text()
    dictionary = (ROOT/'docs/RELATIONAL_DATA_DICTIONARY.md').read_text(encoding='utf-8')
    columns = foreign_keys = 0
    for name, table in inventory['tables'].items():
        assert f'{name} [label=' in dot, name
        assert f'{name.upper()} {{' in mermaid, name
        node = next(line for line in dot.splitlines() if line.startswith(name+' [label='))
        for column in table['columns']:
            columns += 1
            assert f'PORT="{column["name"]}"' in node, (name, column['name'])
            section = dictionary.split('## '+name+'\n', 1)[1].split('\n## ', 1)[0]
            assert f'| {column["name"]} |' in section
            foreign_keys += len(column['foreign_keys'])
    assert len(re.findall(r'^\w+:\w+ -> ', dot, re.M)) == foreign_keys
    assert len(inventory['tables']) == 14 and columns == 88 and foreign_keys == 25
    rendered = json.loads((ROOT/'docs/diagrams/render-verification.json').read_text())
    assert len(rendered['diagrams']) == 8
    for diagram in rendered['diagrams']:
        base = ROOT/'docs/diagrams'/diagram['diagram']
        ET.parse(base.with_suffix('.svg'))
        png = base.with_suffix('.png').read_bytes()
        assert png[:8] == b'\x89PNG\r\n\x1a\n'
        assert struct.unpack('>II', png[16:24]) == (diagram['width'], diagram['height'])
        assert diagram['width'] >= 3600 and not diagram['warnings']
    for name, collection in inventory['mongo'].items():
        exported = json.loads((ROOT/f'database/nosql/{name}.schema.json').read_text())
        assert exported['$jsonSchema'] == collection['schema']
    result = {'result': 'passed', 'database_access': 'none', 'tables': 14,
              'columns': columns, 'foreign_key_edges': foreign_keys,
              'mongo_schema_exports': len(inventory['mongo']), 'svg_png_pairs': 8,
              'minimum_png_width': 3600,
              'limits': 'Checks coverage, schema export equality, SVG XML and PNG dimensions. Visual inspection is separate; Mermaid source is not rendered by this check.'}
    (ROOT/'database/documentation/offline-verification.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
