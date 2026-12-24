"""Build shipment investigation fixture from the synthetic input workbook."""
import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import openpyxl
from convert_shipments import sheet_rows, text, utc, build


def timestamp(value):
    return value.isoformat() if isinstance(value, datetime) else text(value)


def naive(value):
    if isinstance(value, datetime):
        return value if value.tzinfo is None else None
    try:
        parsed = datetime.fromisoformat(str(value))
        return parsed if parsed.tzinfo is None else None
    except (ValueError, TypeError):
        return None


def utc_text(value):
    parsed = utc(value)
    return parsed.isoformat().replace('+00:00', 'Z') if parsed else ''


def create_details(workbook):
    active = {r['id'] for r in build(workbook)}
    details = {identifier: {'legs': [], 'milestones': [], 'evidence': [], 'ports': [], 'sourceEtas': [], 'referenceTime': ''} for identifier in active}
    shipments = {text(r['shipment_no']): r for r in sheet_rows(workbook, 'Shipments', notice=True) if text(r['shipment_no']) in active}
    location_rows = {text(r['location_id']): r for r in sheet_rows(workbook, 'Scenario_Locations') if r['location_id']}
    locations = {key: text(row['location_name']) for key, row in location_rows.items()}

    def location(identifier):
        row = location_rows.get(text(identifier))
        if not row:
            return None
        lat, lon = row.get('latitude'), row.get('longitude')
        if isinstance(lat, bool) or isinstance(lon, bool) or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        return {'name': text(row['location_name']), 'latitude': lat, 'longitude': lon, 'timezone': text(row.get('iana_timezone')), 'provenance': text(row.get('coordinate_provenance'))}

    clocks = defaultdict(list)
    for row in sheet_rows(workbook, 'Scenario_Clock'):
        clocks[text(row['shipment_no'])].append((text(row['scenario_id']), utc(row['as_of_utc'])))
    for identifier in active:
        if len(clocks[identifier]) == 1 and clocks[identifier][0][1]:
            details[identifier]['referenceTime'] = clocks[identifier][0][1].isoformat().replace('+00:00', 'Z')

    # Preserve each source independently; never combine values across scopes.
    sources = [('ECC', 'PLANNED'), ('SAP_EM', 'ESTIMATED'), ('FORWARDER', 'ESTIMATED'), ('JDA_DERIVED', 'DERIVED_PLANNING_DATE')]
    snapshots = defaultdict(list)
    scenarios = defaultdict(set)
    for row in sheet_rows(workbook, 'ETA_Snapshots'):
        identifier, scenario = text(row['shipment_no']), text(row['scenario_id'])
        if identifier in active:
            scenarios[identifier].add(scenario)
            snapshots[(identifier, scenario, text(row['source']))].append(row)
    for identifier in active:
        for source, kind in sources:
            result = {'source': source, 'value': '', 'timeKind': '', 'scope': '', 'received': '', 'zone': '', 'scenarioId': '', 'reference': '', 'derived': source == 'JDA_DERIVED', 'stale': None, 'reason': ''}
            if len(clocks[identifier]) == 1:
                scenario, clock = clocks[identifier][0]
                if clock and scenarios[identifier] == {scenario}:
                    eligible = []
                    for row in snapshots[(identifier, scenario, source)]:
                        value, received = utc(row['eta_utc']), utc(row['received_utc'])
                        if text(row['time_kind']) == kind and text(row['eta_scope']) and value and received and received <= clock:
                            eligible.append(row)
                    if eligible:
                        newest = max(utc(row['received_utc']) for row in eligible)
                        latest = [row for row in eligible if utc(row['received_utc']) == newest]
                        # Ties with different values or scopes are ambiguous.
                        signatures = {(utc(row['eta_utc']), text(row['eta_scope']), text(row['time_kind'])) for row in latest}
                        if len(signatures) > 1:
                            result['reason'] = 'Conflicting latest source records'
                        if len(signatures) == 1:
                            row = latest[0]
                            refs = {text(item.get('source_reference')) for item in latest}
                            result.update(value=utc_text(row['eta_utc']), timeKind=kind, scope=text(row['eta_scope']), received=utc_text(row['received_utc']), zone='UTC', scenarioId=scenario, reference=next(iter(refs)) if len(refs) == 1 else '', stale=(clock - newest > timedelta(hours=48)) if source in ('SAP_EM', 'FORWARDER') else None)
            elif not clocks[identifier] and not scenarios[identifier] and source == 'ECC':
                # The shipment plan is date-only; it has no reported time or UTC zone.
                planned = text(shipments[identifier]['ecc_planned_arrival_date'])[:10]
                try:
                    datetime.strptime(planned, '%Y-%m-%d')
                except ValueError:
                    pass
                else:
                    result.update(value=planned, timeKind='PLANNED', scope='Shipment destination', zone='date only')
            details[identifier]['sourceEtas'].append(result)
    for identifier, row in shipments.items():
        details[identifier]['ports'] = [text(row.get(k)) for k in ('port_of_loading', 'port_of_discharge') if row.get(k)]
    for row in sheet_rows(workbook, 'Shipment_Legs'):
        identifier = text(row['shipment_no'])
        if identifier not in active or len(clocks[identifier]) != 1: continue
        scenario, clock = clocks[identifier][0]
        updated = utc(row['last_updated_utc'])
        if not clock or text(row['scenario_id']) != scenario or not updated or updated > clock: continue
        def actual(field):
            value = utc(row[field])
            return utc_text(row[field]) if value and value <= clock else ''
        details[identifier]['legs'].append({'sequence': row['sequence'] if isinstance(row['sequence'], int) else 0, 'type': text(row['leg_type']), 'from': locations.get(text(row['from_location_id']), text(row['from_location_id'])), 'to': locations.get(text(row['to_location_id']), text(row['to_location_id'])), 'mode': text(row['mode']), 'status': text(row['status']), 'plannedDeparture': utc_text(row['planned_departure_utc']), 'actualDeparture': actual('actual_departure_utc'), 'planned': utc_text(row['planned_arrival_utc']), 'estimated': utc_text(row['forecast_arrival_utc']), 'actual': actual('actual_arrival_utc'), 'updated': utc_text(row['last_updated_utc']), 'fromLocation': location(row['from_location_id']), 'toLocation': location(row['to_location_id'])})
    for row in sheet_rows(workbook, 'Milestone_Expectations'):
        identifier = text(row['shipment_no'])
        if identifier not in active or len(clocks[identifier]) != 1: continue
        scenario, clock = clocks[identifier][0]
        received = utc(row['received_utc'])
        if not clock or text(row['scenario_id']) != scenario or not received or received > clock: continue
        actual = utc(row['actual_utc'])
        details[identifier]['milestones'].append({'name': text(row['event_code']).replace('_', ' ').title(), 'location': locations.get(text(row['location_id']), text(row['location_id'])), 'planned': utc_text(row['planned_utc']), 'estimated': utc_text(row['estimate_utc']), 'actual': utc_text(row['actual_utc']) if actual and actual <= clock else '', 'status': text(row['status']), 'source': text(row['source']), 'updated': utc_text(row['received_utc']), 'zone': 'UTC', 'order': 0})
        details[identifier]['milestones'][-1].update(eventCode=text(row['event_code']), locationId=text(row['location_id']), recordKind='scenario')
        if text(row['event_code']).upper() == 'ROAD_CHECKPOINT':
            event = details[identifier]['milestones'][-1]
            event['checkpointType'] = 'ROAD_CHECKPOINT'
            event['checkpointLocation'] = location(row['location_id'])
            sequence = row.get('leg_sequence')
            event['legSequence'] = sequence if type(sequence) is int and sequence > 0 else None
    # Interpret the workbook's selectors as normalization metadata, not as
    # shipment identity rules. Unknown or ambiguous selectors are omitted.
    policies = []
    for row in sheet_rows(workbook, 'Legacy_Normalization'):
        match = re.fullmatch(r'shipment_no begins (\S+)', text(row['record_selector']))
        if match:
            policies.append((match.group(1), text(row['timezone_handling']), text(row['snapshot'])))

    def policy(identifier):
        matches = [(zone, snapshot) for prefix, zone, snapshot in policies if identifier.startswith(prefix)]
        if len(matches) != 1:
            return None, None
        zone, snapshot = matches[0]
        if zone.startswith('Destination DC local'):
            try:
                return 'destination local', datetime.strptime(snapshot, '%Y-%m-%d %H:%M local')
            except ValueError:
                return None, None
        if zone.startswith('UTC') and len(clocks[identifier]) == 1 and clocks[identifier][0][1]:
            return 'UTC', clocks[identifier][0][1].replace(tzinfo=None)
        return None, None

    for row in sheet_rows(workbook, 'EM_Milestones', notice=True):
        identifier = text(row['shipment_no'])
        if identifier not in active: continue
        zone, clock = policy(identifier)
        reported, actual = naive(row['reported_ts']), naive(row['actual_event_ts'])
        if not clock or not reported or reported > clock: continue
        details[identifier]['milestones'].append({'name': text(row['event_description']) or text(row['event_code']), 'location': text(row['location_name']), 'planned': timestamp(row['expected_ts_initial']), 'estimated': timestamp(row['expected_ts_current']), 'actual': timestamp(row['actual_event_ts']) if actual and actual <= clock else '', 'status': text(row['event_status']), 'source': text(row['reported_by']), 'updated': timestamp(row['reported_ts']), 'zone': zone, 'order': row['event_seq'] if isinstance(row['event_seq'], int) else 0})
        details[identifier]['milestones'][-1].update(eventCode=text(row['event_code']), locationId=text(row.get('location_id')), recordKind='EM')
    for row in sheet_rows(workbook, 'Forwarder_EDI_Status', notice=True):
        identifier = text(row['shipment_no'])
        if identifier not in active: continue
        zone, clock = policy(identifier)
        received, occurred = naive(row['message_received_ts']), naive(row['status_ts'])
        if not clock or not received or received > clock or not occurred or occurred > clock: continue
        details[identifier]['evidence'].append({'description': text(row['status_description']), 'location': text(row['status_location']), 'source': text(row['carrier_scac']), 'occurred': timestamp(row['status_ts']), 'received': timestamp(row['message_received_ts']), 'zone': zone})
    for detail in details.values():
        detail['legs'].sort(key=lambda leg: leg['sequence'])
        detail['milestones'].sort(key=lambda event: event['order'])
        detail['evidence'].sort(key=lambda event: event['received'], reverse=True)
        detail['evidence'] = detail['evidence'][:5]
    return details


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'src/features/shipments/data/investigations.json')
    args = parser.parse_args()
    workbook = openpyxl.load_workbook(args.workbook, read_only=True, data_only=True)
    data = create_details(workbook)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Wrote details for {len(data)} shipments to {args.output}')


if __name__ == '__main__': main()

