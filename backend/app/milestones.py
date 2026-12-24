"""Compare same-time milestone reports without discarding provenance."""


def same_milestone(events):
    if len(events) <= 1:
        return True
    # Explicit source identifiers only: display labels alone cannot establish
    # that differently named/location-formatted records describe one event.
    keys = [(str(event.get('eventCode', '')).strip().upper(), str(event.get('locationId', '')).strip().upper()) for event in events]
    if all(code and location for code, location in keys):
        return len(set(keys)) == 1
    if len({code for code, _ in keys if code}) > 1 or len({location for _, location in keys if location}) > 1:
        return False
    labels = {(str(event.get('name', '')).strip().upper(), str(event.get('location', '')).strip().casefold()) for event in events}
    return len(labels) == 1


def provenance(events):
    return [{'source': event.get('source', ''), 'recordKind': event.get('recordKind', ''), 'name': event.get('name', ''), 'location': event.get('location', ''), 'updated': event.get('updated', '')} for event in events]
