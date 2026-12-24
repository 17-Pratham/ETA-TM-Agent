"""Synthetic completed-shipment history, isolated from ETA calculations."""
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from statistics import median
from zipfile import BadZipFile

import openpyxl

from .external import iso

MIN_SAMPLE = 5
HISTORY_PATH = Path(__file__).resolve().parents[2] / 'data/mock/history/SBD_Historical_Shipments.xlsx'


def _text(value):
    return ' '.join(str(value).split()).casefold() if value is not None else ''


def _date(value):
    if isinstance(value, datetime):
        return value.date() if value.tzinfo is None else None
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
        return parsed.date() if parsed.tzinfo is None else None
    except ValueError:
        return None


def _rows(sheet):
    rows = sheet.iter_rows(values_only=True)
    headers = next(rows)
    if len(set(headers)) != len(headers):
        raise ValueError('Ambiguous historical columns')
    return [dict(zip(headers, row)) for row in rows]


@lru_cache(maxsize=2)
def _load(path, modified_ns, size):
    del modified_ns, size
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        shipments = _rows(workbook['Shipments'])
        arrivals = _rows(workbook['Actual_Arrivals'])
        policies = _rows(workbook['Legacy_Normalization'])
        matching = [row for row in policies if row.get('record_selector') == 'shipment_no begins 000100' and str(row.get('timezone_handling', '')).startswith('Destination DC local')]
        if len(matching) != 1:
            raise ValueError('Historical timezone policy is missing or ambiguous')
        required_shipments = {'shipment_no', 'inbound_delivery_no', 'dest_plant', 'origin_location', 'dest_plant_name', 'mode', 'forwarding_agent_name', 'ship_date', 'ecc_planned_arrival_date', 'ecc_shipment_status'}
        required_arrivals = {'shipment_no', 'inbound_delivery_no', 'dest_plant', 'actual_dock_arrival_ts', 'gr_posting_date', 'gr_status'}
        if not shipments or not arrivals or not required_shipments <= shipments[0].keys() or not required_arrivals <= arrivals[0].keys():
            raise ValueError('Historical columns unavailable')
        return shipments, arrivals
    finally:
        workbook.close()


def historical_evidence(record, path=HISTORY_PATH):
    shipment, detail = record['shipment'], record['investigation']
    clock = iso(detail.get('referenceTime'))
    result = {'status': 'insufficient comparable history', 'dataType': 'synthetic historical data', 'asOf': detail.get('referenceTime') or None,
              'sampleSize': 0, 'minimumSample': MIN_SAMPLE, 'excluded': {}, 'matching': {'origin': shipment.get('origin'), 'destination': shipment.get('destination'), 'mode': shipment.get('mode'), 'carrier': None},
              'metrics': None, 'limitations': ['Calendar-day measurements use destination-local source dates; time of day and exact transit hours are not inferred.', 'Historical evidence is descriptive and does not adjust or predict the shipment ETA.']}
    if not clock:
        result['reason'] = 'A timezone-aware scenario cutoff is unavailable.'
        return result
    key = tuple(_text(shipment.get(field)) for field in ('origin', 'destination', 'mode'))
    if not all(key):
        result['reason'] = 'Origin, destination or transport mode is missing.'
        return result
    try:
        stat = path.stat()
        shipments, arrivals = _load(str(path), stat.st_mtime_ns, stat.st_size)
    except (OSError, ValueError, KeyError, TypeError, StopIteration, EOFError, BadZipFile, openpyxl.utils.exceptions.InvalidFileException):
        result['reason'] = 'The synthetic history workbook or its required data is unavailable.'
        return result
    shipment_counts = Counter(_text(row.get('shipment_no')) for row in shipments if _text(row.get('shipment_no')))
    arrival_by_id = defaultdict(list)
    for row in arrivals:
        arrival_by_id[_text(row.get('shipment_no'))].append(row)
    excluded = Counter()
    eligible = []
    for row in shipments:
        if tuple(_text(row.get(field)) for field in ('origin_location', 'dest_plant_name', 'mode')) != key:
            continue
        identifier = _text(row.get('shipment_no'))
        if not identifier or identifier == _text(shipment.get('id')) or shipment_counts[identifier] != 1 or len(arrival_by_id[identifier]) != 1:
            excluded['ambiguous or missing join'] += 1
            continue
        arrival = arrival_by_id[identifier][0]
        if not _text(row.get('inbound_delivery_no')) or not _text(row.get('dest_plant')) or _text(row.get('inbound_delivery_no')) != _text(arrival.get('inbound_delivery_no')) or _text(row.get('dest_plant')) != _text(arrival.get('dest_plant')):
            excluded['ambiguous or missing join'] += 1
            continue
        if not _text(row.get('ecc_shipment_status')).startswith('7 -') or _text(arrival.get('gr_status')) != 'posted':
            excluded['not completed or not posted'] += 1
            continue
        # The history workbook declares destination-local timestamps only for
        # the original 000100 series; do not silently apply that policy elsewhere.
        if not identifier.startswith('000100'):
            excluded['unknown timestamp policy'] += 1
            continue
        shipped, planned = _date(row.get('ship_date')), _date(row.get('ecc_planned_arrival_date'))
        arrived, posted = _date(arrival.get('actual_dock_arrival_ts')), _date(arrival.get('gr_posting_date'))
        if not all((shipped, planned, arrived, posted)) or arrived < shipped or posted < arrived:
            excluded['invalid or incomplete dates'] += 1
            continue
        # End of each local calendar day plus 14 hours bounds all UTC offsets;
        # this is conservative even without a validated destination IANA zone.
        try:
            latest_known = datetime.combine(max(arrived, posted) + timedelta(days=1), time.min, tzinfo=timezone.utc) + timedelta(hours=14)
        except OverflowError:
            excluded['invalid or incomplete dates'] += 1
            continue
        if latest_known > clock:
            excluded['outcome not yet available by cutoff'] += 1
            continue
        eligible.append({'carrier': _text(row.get('forwarding_agent_name')), 'transit': (arrived - shipped).days, 'delay': (arrived - planned).days})
    carrier = _text(shipment.get('carrier'))
    same_carrier = [item for item in eligible if carrier and item['carrier'] == carrier]
    if len(same_carrier) >= MIN_SAMPLE:
        excluded['different carrier'] += len(eligible) - len(same_carrier)
        eligible = same_carrier
        result['matching']['carrier'] = shipment.get('carrier')
    result['excluded'] = dict(excluded)
    result['sampleSize'] = len(eligible)
    if len(eligible) < MIN_SAMPLE:
        result['reason'] = 'Fewer than five eligible comparable completed shipments.'
        return result
    delayed = [row['delay'] for row in eligible if row['delay'] > 0]
    result.update(status='available', metrics={'medianTransitCalendarDays': median(row['transit'] for row in eligible), 'lateCount': len(delayed), 'latePercent': round(100 * len(delayed) / len(eligible), 1), 'medianLateCalendarDays': median(delayed) if delayed else None})
    return result
