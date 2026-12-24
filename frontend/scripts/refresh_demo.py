"""Refresh one synthetic demo scenario, preserving a timestamped workbook backup."""
import argparse
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import openpyxl
from generate_active import DEFAULT_INPUT, DEFAULT_OUTPUT, generate


def rows(sheet):
    headers = {str(c.value): c.column for c in sheet[1] if c.value is not None}
    return headers, list(sheet.iter_rows(min_row=2))


def matches(workbook, sheet, **criteria):
    headers, data = rows(workbook[sheet])
    missing = set(criteria) - set(headers)
    if missing: raise ValueError(f'{sheet}: missing columns {sorted(missing)}')
    return headers, [row for row in data if all(str(row[headers[k]-1].value or '') == str(v) for k, v in criteria.items())]


def one(workbook, sheet, **criteria):
    headers, found = matches(workbook, sheet, **criteria)
    if len(found) != 1: raise ValueError(f'{sheet}: expected one matching record, found {len(found)}')
    return headers, found[0]


def set_values(headers, row, **values):
    for key, value in values.items():
        if key not in headers: raise ValueError(f'Missing column: {key}')
        row[headers[key]-1].value = value


def update_workbook(workbook, identifier, current, minutes):
    if current.tzinfo is None: raise ValueError('Clock must include a timezone')
    if not 1 <= minutes <= 25: raise ValueError('Departure interval must be between 1 and 25 minutes')
    clock = current.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
    road_depart = clock + timedelta(minutes=minutes)
    arrival = road_depart + timedelta(hours=6)
    ocean_arrival, handling_end = clock - timedelta(minutes=50), clock - timedelta(minutes=20)
    sh, shipment = one(workbook, 'Shipments', shipment_no=identifier)
    if shipment[sh['ecc_shipment_status']-1].value != '5 - Shipment start (in transit)': raise ValueError('Selected shipment is not active')
    lane, carrier = shipment[sh['lane_id']-1].value, shipment[sh['carrier_scac']-1].value
    ch, clock_row = one(workbook, 'Scenario_Clock', shipment_no=identifier)
    scenario = clock_row[ch['scenario_id']-1].value
    lh, legs = matches(workbook, 'Shipment_Legs', shipment_no=identifier, scenario_id=scenario)
    by_sequence = {row[lh['sequence']-1].value: row for row in legs}
    if len(legs) != 3 or set(by_sequence) != {1, 2, 3}: raise ValueError('Demo requires exactly three ordered legs')
    ocean, handling, road = (by_sequence[i] for i in (1, 2, 3))
    def val(row, name): return row[lh[name]-1].value
    if str(val(ocean, 'mode')).upper() != 'OCEAN' or str(val(handling, 'mode')).upper() != 'HANDLING' or not str(val(road, 'mode')).upper().startswith('ROAD') or val(ocean, 'to_location_id') != val(handling, 'from_location_id') or val(handling, 'to_location_id') != val(road, 'from_location_id'):
        raise ValueError('Demo legs are not a continuous ocean, handling and road journey')
    jh, candidates = matches(workbook, 'JDA_LeadTimes', lane_id=lane, carrier_scac=carrier)
    valid = []
    for row in candidates:
        try:
            days = int(row[jh['planned_leadtime_days']-1].value)
            start_date = datetime.fromisoformat(str(row[jh['effective_from_date']-1].value)).date()
            end_date = datetime.fromisoformat(str(row[jh['effective_to_date']-1].value)).date()
            departure_date = arrival.date() - timedelta(days=days)
            if start_date <= departure_date <= end_date: valid.append((departure_date, days))
        except (TypeError, ValueError, OverflowError):
            continue
    if len(valid) != 1: raise ValueError('Cannot determine a unique effective synthetic JDA lead time')
    ship_date, lead_days = valid[0]
    ocean_depart = datetime.combine(ship_date, datetime.min.time()) + timedelta(hours=10)
    jda_arrival = ocean_depart + timedelta(days=lead_days)
    if ocean_depart >= ocean_arrival: raise ValueError('Synthetic ocean departure must precede arrival')
    set_values(sh, shipment, ship_date=ship_date.isoformat()+' 00:00:00', ship_ts=ocean_depart.isoformat(sep=' '), ecc_planned_arrival_date=arrival.date().isoformat()+' 00:00:00', po_schedule_line_date=arrival.date().isoformat()+' 00:00:00')
    set_values(ch, clock_row, as_of_utc=clock, note='Synthetic demo only; scenario and linked events refreshed relative to UTC. No live vehicle or verified route.')
    set_values(lh, ocean, planned_departure_utc=ocean_depart, actual_departure_utc=ocean_depart, planned_arrival_utc=ocean_arrival, actual_arrival_utc=ocean_arrival, forecast_arrival_utc=ocean_arrival, status='COMPLETED', last_updated_utc=ocean_arrival)
    set_values(lh, handling, planned_departure_utc=ocean_arrival, actual_departure_utc=ocean_arrival, planned_arrival_utc=handling_end, actual_arrival_utc=handling_end, forecast_arrival_utc=handling_end, status='COMPLETED', last_updated_utc=handling_end)
    set_values(lh, road, planned_departure_utc=road_depart, actual_departure_utc=None, planned_arrival_utc=arrival, actual_arrival_utc=None, forecast_arrival_utc=arrival, status='PENDING', last_updated_utc=clock-timedelta(minutes=5))
    mh, milestone = one(workbook, 'Milestone_Expectations', shipment_no=identifier, scenario_id=scenario, event_code='CUSTOMS_CLEARED')
    set_values(mh, milestone, planned_utc=handling_end, estimate_utc=handling_end, actual_utc=handling_end, received_utc=handling_end, source='POC_SYNTHETIC', status='REPORTED')
    eh, eta_rows = matches(workbook, 'ETA_Snapshots', shipment_no=identifier, scenario_id=scenario)
    expected = {'ECC', 'SAP_EM', 'FORWARDER', 'JDA_DERIVED'}
    if len(eta_rows) != 4 or {r[eh['source']-1].value for r in eta_rows} != expected: raise ValueError('Unexpected ETA source records')
    for row in eta_rows:
        source = row[eh['source']-1].value
        set_values(eh, row, eta_utc=jda_arrival if source == 'JDA_DERIVED' else arrival, received_utc=clock-timedelta(days=1) if source == 'ECC' else clock-timedelta(minutes=5))
    for code, loc, event_time in [('DEPART_ORIGIN', val(ocean, 'from_location_id'), ocean_depart), ('ARRIVE_PORT', val(ocean, 'to_location_id'), ocean_arrival), ('CUSTOMS_CLEARED', val(handling, 'to_location_id'), handling_end), ('ARRIVED_DC', val(road, 'to_location_id'), arrival), ('DEPART_ORIGIN', val(road, 'from_location_id'), road_depart)]:
        h, matching = matches(workbook, 'EM_Milestones', shipment_no=identifier, event_code=code, location_id=loc)
        if not matching and code in ('CUSTOMS_CLEARED', 'DEPART_ORIGIN') and loc == val(road, 'from_location_id'):
            continue
        if len(matching) != 1:
            raise ValueError(f'EM_Milestones: expected one matching {code} record, found {len(matching)}')
        row = matching[0]
        pending = (code == 'ARRIVED_DC' and loc == val(road, 'to_location_id')) or (code == 'DEPART_ORIGIN' and loc == val(road, 'from_location_id'))
        set_values(h, row, expected_ts_initial=event_time, expected_ts_current=event_time, actual_event_ts=None if pending else event_time, reported_ts=clock-timedelta(minutes=5) if pending else event_time, event_status='PLANNED' if pending else 'REPORTED', reported_by='POC_SYNTHETIC')
        if pending and code == 'DEPART_ORIGIN': set_values(h, row, event_description='Inland road departure - planned synthetic')
    location_headers, road_origin = one(workbook, 'Scenario_Locations', location_id=val(road, 'from_location_id'))
    origin_name = road_origin[location_headers['location_name']-1].value
    if not origin_name: raise ValueError('Road origin name is missing')
    fh, forwarder = one(workbook, 'Forwarder_EDI_Status', shipment_no=identifier)
    set_values(fh, forwarder, status_code='X3', status_description='Arrived at pickup location - synthetic', status_location=f'{origin_name} (synthetic)', status_ts=clock-timedelta(minutes=5), message_received_ts=clock-timedelta(minutes=5), carrier_eta_ts=arrival)
    ih, inbox = one(workbook, 'Scenario_Event_Inbox', scenario_id=scenario, shipment_reference=identifier)
    set_values(ih, inbox, event_occurred_utc=clock-timedelta(minutes=5), received_utc=clock-timedelta(minutes=5), notes='Synthetic pre-departure status; not a live update')
    return clock, road_depart, arrival



def unchanged_rows(workbook, identifier, scenario):
    """Capture every row except selected records in the explicitly edited sheets."""
    editable = {'Shipments', 'Scenario_Clock', 'Shipment_Legs', 'Milestone_Expectations', 'ETA_Snapshots', 'EM_Milestones', 'Forwarder_EDI_Status', 'Scenario_Event_Inbox'}
    snapshot = {}
    for sheet in workbook:
        iterator = iter(sheet.values)
        header = next(iterator, ())
        index = {value: i for i, value in enumerate(header) if isinstance(value, str)}
        kept = [tuple(header)]
        for row in iterator:
            selected = False
            if sheet.title in editable:
                id_fields = [field for field in ('shipment_no', 'shipment_reference') if field in index]
                if id_fields:
                    selected = any(index[field] < len(row) and str(row[index[field]]) == str(identifier) for field in id_fields)
                elif 'scenario_id' in index:
                    selected = index['scenario_id'] < len(row) and str(row[index['scenario_id']]) == str(scenario)
            if not selected: kept.append(tuple(row))
        snapshot[sheet.title] = kept
    return snapshot

def refresh(path, output, identifier, minutes, current=None):
    path, output = Path(path), Path(output)
    backup_dir = path.parent / 'backups'
    backup_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = backup_dir / (path.stem + '-' + stamp + path.suffix)
    shutil.copy2(path, backup)
    temp_path = None
    try:
        workbook = openpyxl.load_workbook(path)
        try:
            _, selected_clock = one(workbook, 'Scenario_Clock', shipment_no=identifier)
            selected_headers, _ = rows(workbook['Scenario_Clock'])
            scenario_id = selected_clock[selected_headers['scenario_id']-1].value
            original = unchanged_rows(workbook, identifier, scenario_id)
            # General-formatted ISO dates must remain dates after the round trip.
            workbook.iso_dates = True
            times = update_workbook(workbook, identifier, current or datetime.now(timezone.utc), minutes)
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.xlsx', delete=False) as temp:
                temp_path = Path(temp.name)
            workbook.save(temp_path)
        finally:
            workbook.close()
        # Validate both datasets before touching the active workbook or bundle.
        check = openpyxl.load_workbook(temp_path, read_only=True, data_only=True)
        try:
            from convert_shipments import build
            from convert_investigations import create_details
            if unchanged_rows(check, identifier, scenario_id) != original:
                raise ValueError('Unrelated workbook data changed during the save; refresh aborted')
            active = build(check)
            details = create_details(check)
            if {r['id'] for r in active} != set(details) or identifier not in details: raise ValueError('Generated data does not match active shipments')
        finally:
            check.close()
        os.replace(temp_path, path)
        try:
            generate(path, output)
        except Exception:
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.xlsx', delete=False) as temp:
                restore = Path(temp.name)
            try:
                shutil.copy2(backup, restore)
                os.replace(restore, path)
            finally:
                restore.unlink(missing_ok=True)
            raise
        return backup, times
    finally:
        if temp_path: temp_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--shipment', default='0002000001', help='Synthetic demo shipment ID (text)')
    parser.add_argument('--departure-minutes', type=int, default=20)
    args = parser.parse_args()
    backup, (clock, departure, arrival) = refresh(args.workbook, args.output, args.shipment, args.departure_minutes)
    print(f'Synthetic shipment {args.shipment}: replay {clock.isoformat()}Z; planned road departure {departure.isoformat()}Z; planned arrival {arrival.isoformat()}Z')
    print(f'Workbook backup: {backup}')


if __name__ == '__main__': main()
