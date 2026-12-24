"""Generate both active fixtures together, replacing one bundle atomically."""
import argparse
import json
import os
import tempfile
from pathlib import Path
import openpyxl
from convert_shipments import build
from convert_investigations import create_details

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / 'data/mock/active/SBD_Active_Shipments.xlsx'
DEFAULT_OUTPUT = ROOT / 'frontend/src/features/shipments/data/active-shipments.json'


def generate(source, output):
    workbook = openpyxl.load_workbook(source, read_only=True, data_only=True)
    try:
        shipments = build(workbook)
        investigations = create_details(workbook)
    finally:
        workbook.close()
    if set(investigations) != {s['id'] for s in shipments}:
        raise ValueError('Shipment and investigation identifiers do not match')
    payload = {'source': source.name, 'shipments': shipments, 'investigations': investigations}
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=output.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, output)
    finally:
        if temp and temp.exists():
            temp.unlink()
    return len(shipments), len(investigations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    count, details = generate(args.workbook, args.output)
    print(f'Generated {count} shipments and {details} investigations from {args.workbook.name}')


if __name__ == '__main__':
    main()
