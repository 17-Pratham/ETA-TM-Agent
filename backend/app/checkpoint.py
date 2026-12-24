"""Select an explicitly linked, synthetic road checkpoint from the replay."""
from .external import iso, valid_location


def road_checkpoint(record, leg):
    detail = record['investigation']
    clock = iso(detail.get('referenceTime'))
    if not clock:
        return None
    eligible = []
    for event in detail.get('milestones', []):
        actual = iso(event.get('actual'))
        received = iso(event.get('updated'))
        if event.get('zone') != 'UTC' or not actual or not received or actual > clock or received > clock:
            continue
        eligible.append((actual, event))
    if not eligible:
        return None
    latest = max(t for t, _ in eligible)
    events = [event for t, event in eligible if t == latest]
    if len(events) != 1:
        return None
    event = events[0]
    point = event.get('checkpointLocation')
    if (event.get('checkpointType') != 'ROAD_CHECKPOINT' or event.get('legSequence') != leg.get('sequence')
            or not event.get('source') or not valid_location(point) or not point.get('name')
            or str(event.get('location', '')).strip().casefold() != str(point['name']).strip().casefold()):
        return None
    return {'location': point, 'time': latest.isoformat(), 'received': event['updated'], 'source': event['source'], 'kind': 'Synthetic last-reported checkpoint'}
