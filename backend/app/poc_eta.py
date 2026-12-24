"""Illustrative road-leg estimate; separate from the strict route assessment."""
from datetime import datetime, timedelta, timezone
import math
from .external import iso, config
from .checkpoint import road_checkpoint


def _point(location):
    if not isinstance(location, dict): return None
    if not isinstance(location.get('name'), str) or not location['name'].strip(): return None
    lat, lon = location.get('latitude'), location.get('longitude')
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (lat, lon)):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180): return None
    return (location.get('name'), lat, lon)


def poc_assess(record, evidence, calculation_time=None, allow_future=None):
    now = calculation_time or datetime.now(timezone.utc)
    shipment, detail = record['shipment'], record['investigation']
    clock = iso(detail.get('referenceTime'))
    result = {'status': 'Unable to calculate', 'ruleVersion': 'poc-road-proxy-v1', 'shipmentId': shipment.get('id'),
              'referenceTime': detail.get('referenceTime') or None, 'calculatedAt': now.isoformat(),
              'evidenceExpiresAt': None, 'roadLeg': None, 'start': None, 'route': None, 'weather': None,
              'arrival': None, 'arrivalScope': None, 'missing': [], 'warnings': [],
              'weatherAdjustmentSeconds': None, 'weatherTrafficOverlap': 'unknown'}
    # Surface only unexpired evidence for the same shipment and replay, even
    # when a later safety check prevents an ETA calculation.
    if evidence and evidence.get('shipmentId') == shipment.get('id') and clock and iso(evidence.get('scenarioTime')) == clock:
        expiry = iso(evidence.get('expiresAt'))
        if expiry and expiry > now:
            result['evidenceExpiresAt'] = evidence.get('expiresAt')
            route_data, weather_data = evidence.get('traffic') or {}, evidence.get('weather') or {}
            result['route'] = {key: route_data.get(key) for key in ('status', 'provider', 'kind', 'from', 'to', 'retrievedAt', 'travelTimeSeconds', 'noTrafficTravelTimeSeconds', 'includesTraffic', 'limitation')}
            result['weather'] = {key: weather_data.get(key) for key in ('status', 'provider', 'kind', 'location', 'description', 'retrievedAt', 'validFrom', 'validTo')}
            result['weather']['relevance'] = 'Not established'
    def fail(reason):
        result['missing'].append(reason)
        return result
    if not clock: return fail('A UTC scenario replay time is unavailable.')
    legs = sorted(detail.get('legs', []), key=lambda x: x.get('sequence', 0))
    if not legs or [leg.get('sequence') for leg in legs] != list(range(1, len(legs) + 1)):
        return fail('The ordered shipment leg sequence is missing or incomplete.')
    remaining = [(i, leg) for i, leg in enumerate(legs) if str(leg.get('mode', '')).upper().startswith('ROAD') and not leg.get('actual')]
    if not remaining: return fail('No remaining road leg is available.')
    index, leg = remaining[0]
    result['roadLeg'] = {key: leg.get(key) for key in ('sequence', 'from', 'to', 'mode')}
    for previous, following in zip(legs[:index], legs[1:index+1]):
        actual = iso(previous.get('actual'))
        if not actual or actual > clock or str(previous.get('to', '')).strip().casefold() != str(following.get('from', '')).strip().casefold():
            return fail('Earlier legs or their transitions are not confirmed complete.')
    if 'actualDeparture' not in leg:
        return fail('Actual departure availability is unknown.')
    checkpoint = road_checkpoint(record, leg)
    departed = iso(leg.get('actualDeparture'))
    checkpoint_mode = bool(departed and checkpoint and leg.get('status', '').upper() in ('IN_TRANSIT', 'IN TRANSIT', 'STARTED'))
    if leg.get('actualDeparture') or leg.get('status', '').upper() != 'PENDING':
        if not checkpoint_mode:
            return fail('The road leg may already have departed; its current position and remaining route are not established.')
        reported = iso(checkpoint['time'])
        if departed > reported or reported > now or iso(checkpoint['received']) > now or clock - reported > timedelta(minutes=30) or abs((now - clock).total_seconds()) > 1800:
            return fail('The synthetic checkpoint is not sufficiently recent or does not follow the road departure.')
        start = now
        result['start'] = {'location': checkpoint['location']['name'], 'time': now.isoformat(), 'kind': checkpoint['kind'], 'reportedAt': checkpoint['time'], 'source': checkpoint['source']}
        result['warnings'].append('POC assumption: the vehicle is at the last-reported synthetic checkpoint at calculation time; this is not live tracking.')
    else:
        start = iso(leg.get('plannedDeparture'))
    if not start:
        return fail('A timezone-aware planned road departure is unavailable.')
    if not checkpoint_mode:
        result['start'] = {'location': leg.get('from'), 'time': start.isoformat(), 'kind': 'Planned'}
    if start < clock:
        return fail('The planned departure precedes the scenario replay time; the current position is unknown.')
    for milestone in ([] if checkpoint_mode else detail.get('milestones', [])):
        actual = milestone.get('actual', '')
        if milestone.get('zone') == 'UTC' and actual:
            timestamp = iso(actual.replace(' ', 'T') if actual.endswith('Z') else actual.replace(' ', 'T') + 'Z')
            name = str(milestone.get('name', '')).strip().upper()
            if timestamp and timestamp <= clock and name.startswith('DEPART') and str(milestone.get('location', '')).strip().casefold() == str(leg.get('from', '')).strip().casefold():
                return fail('A confirmed departure at the road origin exists; the current position is unknown.')
    if not evidence or evidence.get('shipmentId') != shipment.get('id') or iso(evidence.get('scenarioTime')) != clock:
        return fail('Unexpired external evidence for this shipment and replay is unavailable.')
    expires = iso(evidence.get('expiresAt'))
    result['evidenceExpiresAt'] = evidence.get('expiresAt')
    if not expires or expires <= now:
        return fail('External evidence has expired or has no expiry time.')
    route, weather = evidence.get('traffic') or {}, evidence.get('weather') or {}
    result['weather'] = {key: weather.get(key) for key in ('status', 'provider', 'kind', 'location', 'description', 'retrievedAt', 'validFrom', 'validTo')}
    result['weather']['relevance'] = 'Not established'
    result['route'] = {key: route.get(key) for key in ('status', 'provider', 'kind', 'from', 'to', 'retrievedAt', 'travelTimeSeconds', 'noTrafficTravelTimeSeconds', 'includesTraffic', 'limitation')}
    if route.get('status') != 'available' or route.get('provider') != 'TomTom' or route.get('includesTraffic') is not True:
        return fail('A traffic-aware TomTom route estimate is unavailable.')
    route_origin = checkpoint['location'] if checkpoint_mode else leg.get('fromLocation')
    if not _point(route_origin) or not _point(leg.get('toLocation')) or _point(route_origin) != _point(route.get('from')) or _point(leg.get('toLocation')) != _point(route.get('to')):
        return fail('TomTom route endpoints do not match the selected road leg.')
    retrieved = iso(route.get('retrievedAt'))
    if not retrieved or retrieved > now or now - retrieved > timedelta(minutes=10):
        return fail('Traffic evidence is missing, future-dated or older than ten minutes.')
    if abs((retrieved - clock).total_seconds()) > 1800:
        return fail('Traffic retrieval is more than 30 minutes from the scenario replay time.')
    if start < now:
        return fail('The planned departure has passed and the current vehicle position is unknown.')
    if (not checkpoint_mode and start < retrieved) or start - retrieved > timedelta(minutes=30):
        return fail('The planned road departure is outside the supported traffic snapshot window.')
    if not checkpoint_mode and start > retrieved:
        enabled = allow_future if allow_future is not None else config('POC_ALLOW_FUTURE_TRAFFIC_PROXY').lower() == 'true'
        if not enabled:
            return fail('Future-departure traffic proxy mode is disabled; current traffic is not a verified forecast.')
        result['warnings'].append('Illustrative POC assumption: current traffic is used as a proxy for the future planned departure, not as a verified forecast.')
    duration = route.get('travelTimeSeconds')
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        return fail('A valid traffic-aware travel duration is unavailable.')
    arrival = start + timedelta(seconds=duration)
    valid_from, valid_to = iso(weather.get('validFrom')), iso(weather.get('validTo'))
    weather_retrieved = iso(weather.get('retrievedAt'))
    if weather.get('status') == 'available' and weather.get('kind') == 'forecast' and weather_retrieved and weather_retrieved <= now and _point(weather.get('location')) == _point(leg.get('toLocation')) and valid_from and valid_to and valid_from <= arrival < valid_to:
        result['weather']['relevance'] = 'Forecast interval matches the approximate road destination arrival'
    else:
        result['warnings'].append('Weather is missing or its location and validity cannot be matched to the calculated road arrival.')
    result['status'] = 'Calculated'
    result['arrival'], result['arrivalScope'] = arrival.isoformat(), 'ROAD_LEG_ARRIVAL'
    result['warnings'].extend(['This is an illustrative point-to-point route estimate, not the confirmed carrier route, facility position or live tracking.', 'The reported checkpoint or planned departure is a synthetic input, not confirmation of the vehicle location.', 'TomTom duration includes traffic and is used once; no weather minutes are added. Weather and traffic overlap is unknown.', 'Additional weather impact is unassessed; no weather-related cause or delay is established.'])
    if index < len(legs)-1 or str(leg.get('to', '')).strip().casefold() != str(shipment.get('destination', '')).strip().casefold():
        result['warnings'].append('This is a road-leg arrival only; later legs or transitions are not calculated.')
    return result
