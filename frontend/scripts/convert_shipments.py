"""Convert the synthetic workbook to the dashboard fixture (no live data)."""
import argparse
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import openpyxl


def utc(value):
    try:
        # Only call for explicitly UTC-labeled workbook fields. Excel may
        # deserialize these as naive datetime cells.
        if isinstance(value, datetime):
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        if not isinstance(value, str) or not value.endswith('Z'):
            return None
        return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)
    except ValueError:
        return None


REQUIRED = {
    'Shipments': 'shipment_no origin_location dest_plant_name mode forwarding_agent_name ecc_planned_arrival_date ecc_shipment_status port_of_loading port_of_discharge',
    'Scenario_Clock': 'scenario_id shipment_no as_of_utc',
    'ETA_Snapshots': 'scenario_id shipment_no source eta_scope time_kind eta_utc received_utc',
    'Scenario_Locations': 'location_id location_name',
    'Shipment_Legs': 'shipment_no scenario_id sequence leg_type from_location_id to_location_id mode status planned_departure_utc actual_departure_utc planned_arrival_utc forecast_arrival_utc actual_arrival_utc last_updated_utc',
    'Milestone_Expectations': 'shipment_no scenario_id event_code location_id planned_utc estimate_utc actual_utc received_utc source status',
    'Legacy_Normalization': 'scope record_selector timestamp_encoding timezone_handling snapshot',
    'EM_Milestones': 'shipment_no event_seq event_description event_code location_name expected_ts_initial expected_ts_current actual_event_ts reported_ts event_status reported_by',
    'Forwarder_EDI_Status': 'shipment_no message_received_ts status_ts status_description status_location carrier_scac',
}

def sheet_rows(workbook, name, notice=False):
    try:
        rows = workbook[name].iter_rows(values_only=True)
    except KeyError as exc:
        raise ValueError(f'Missing required sheet: {name}') from exc
    required = set(REQUIRED[name].split())
    # Small test workbooks and shipment-only conversion need not contain ports.
    if name == 'Shipments':
        required -= {'port_of_loading', 'port_of_discharge'}
    for headers in rows:
        names = {v for v in headers if isinstance(v, str)}
        if required <= names:
            return (dict(zip(headers, row)) for row in rows)
        if 'shipment_no' in names or ('scenario_id' in names and name != 'Shipments'):
            raise ValueError(f"Sheet {name} missing required columns: {', '.join(sorted(required - names))}")
    raise ValueError(f"Sheet {name} missing header columns: {', '.join(sorted(required))}")


def text(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()[:10]
    return str(value).strip() if value is not None else ''


def build(workbook):
    clocks = defaultdict(list)
    for row in sheet_rows(workbook, 'Scenario_Clock'):
        clocks[(text(row['scenario_id']), text(row['shipment_no']))].append(utc(row['as_of_utc']))
    snapshots = defaultdict(list)
    for row in sheet_rows(workbook, 'ETA_Snapshots'):
        snapshots[(text(row['scenario_id']), text(row['shipment_no']))].append(row)
    by_shipment = defaultdict(list)
    for key in snapshots:
        by_shipment[key[1]].append(key)
    records = []
    for row in sheet_rows(workbook, 'Shipments', notice=True):
        if row['ecc_shipment_status'] != '5 - Shipment start (in transit)' or not row['shipment_no']:
            continue
        identifier = text(row['shipment_no'])
        record = dict(id=identifier, origin=text(row['origin_location']), destination=text(row['dest_plant_name']), mode=text(row['mode']), carrier=text(row['forwarding_agent_name']), plannedEta=text(row['ecc_planned_arrival_date'])[:10], status=text(row['ecc_shipment_status']), latestEta='', etaSource='', etaReceived='', etaFresh=False, arrivalStatus='Not assessed')
        keys = by_shipment[identifier]
        if len(keys) == 1 and len(clocks[keys[0]]) == 1 and clocks[keys[0]][0]:
            key = keys[0]
            clock = clocks[key][0]
            items = snapshots[key]
            planned = [r for r in items if r['source'] == 'ECC' and r['eta_scope'] == 'DC_ARRIVAL' and r['time_kind'] == 'PLANNED' and utc(r['eta_utc']) and utc(r['received_utc']) and utc(r['received_utc']) <= clock]
            estimates = [r for r in items if r['source'] in ('SAP_EM', 'FORWARDER') and r['eta_scope'] == 'DC_ARRIVAL' and r['time_kind'] == 'ESTIMATED' and utc(r['eta_utc']) and utc(r['received_utc']) and utc(r['received_utc']) <= clock]
            if estimates:
                newest = max(utc(r['received_utc']) for r in estimates)
                latest = [r for r in estimates if utc(r['received_utc']) == newest]
                eta_values = {utc(r['eta_utc']) for r in latest}
                if len(eta_values) == 1:
                    eta = next(iter(eta_values))
                    record.update(latestEta=eta.isoformat().replace('+00:00', 'Z'), etaSource=' / '.join(sorted({r['source'] for r in latest})), etaReceived=newest.isoformat().replace('+00:00', 'Z'), etaFresh=clock - newest <= timedelta(hours=48))
                    plans = {utc(r['eta_utc']) for r in planned}
                    if record['etaFresh'] and len(plans) == 1:
                        plan = next(iter(plans))
                        if plan.date().isoformat() == record['plannedEta']:
                            record['arrivalStatus'] = 'Delayed' if eta > plan else 'On track'
        records.append(record)
    ids = [record['id'] for record in records]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate active shipment identifiers')
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'src/features/shipments/data/shipments.json')
    args = parser.parse_args()
    workbook = openpyxl.load_workbook(args.workbook, read_only=True, data_only=True)
    records = build(workbook)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Wrote {len(records)} active shipments to {args.output}')


if __name__ == '__main__':
    main()
