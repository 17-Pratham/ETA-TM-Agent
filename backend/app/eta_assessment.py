"""Conservative remaining-journey assessment; no provider calls or ETA changes."""
from datetime import datetime, timedelta, timezone
import math

from .external import iso
from .recommendation import recommend


def assess(record, evidence, calculation_time=None):
    now = calculation_time or datetime.now(timezone.utc)
    shipment, detail = record['shipment'], record['investigation']
    clock = iso(detail.get('referenceTime'))
    source_recommendation = recommend(shipment, detail)
    result = {'status': 'Unable to calculate', 'arrival': None, 'ruleVersion': 'poc-remaining-journey-v1',
              'scenarioTime': detail.get('referenceTime') or None, 'calculatedAt': now.isoformat(), 'evidenceExpiresAt': evidence.get('expiresAt') if evidence and evidence.get('shipmentId') == shipment.get('id') else None,
              'latestMilestone': None, 'legs': [], 'weather': {'status': 'unavailable', 'numericalAdjustmentSeconds': None, 'overlap': 'unknown'},
              'traffic': None, 'assumptions': [], 'missing': [], 'warnings': [], 'comparison': None,
              'originalPlan': source_recommendation.get('plannedReference'),
              'sourceRecommendation': {'status': source_recommendation.get('status'), 'arrival': source_recommendation.get('arrival'), 'scope': source_recommendation.get('scope')}}
    # Surface cached evidence details even when an earlier prerequisite fails.
    if evidence and evidence.get('shipmentId') == shipment.get('id') and clock and iso(evidence.get('scenarioTime')) == clock:
        weather_data = evidence.get('weather') or {}
        traffic_data = evidence.get('traffic') or {}
        result['weather'].update({key: weather_data.get(key) for key in ('status', 'provider', 'kind', 'retrievedAt', 'validFrom', 'validTo', 'location', 'description')})
        result['traffic'] = {key: traffic_data.get(key) for key in ('status', 'provider', 'retrievedAt', 'travelTimeSeconds', 'limitation')}
    def fail(reason):
        result['missing'].append(reason)
        return result
    if not clock:
        return fail('A valid UTC scenario replay time is unavailable.')
    milestones = []
    for event in detail.get('milestones', []):
        if event.get('zone') != 'UTC' or not event.get('actual'): continue
        value = event['actual'].replace(' ', 'T')
        actual = iso(value if value.endswith('Z') else value + 'Z')
        if actual and actual <= clock:
            milestones.append((actual, event))
    if not milestones:
        return fail('A confirmed UTC milestone at or before the scenario time is required.')
    latest_time = max(t for t, _ in milestones)
    latest = [event for t, event in milestones if t == latest_time]
    if len({(str(x.get('name', '')).strip().upper(), str(x.get('location', '')).strip().casefold()) for x in latest}) != 1:
        return fail('The latest confirmed milestone is ambiguous.')
    milestone = latest[0]
    result['latestMilestone'] = {'name': milestone.get('name', ''), 'location': milestone.get('location', ''), 'actual': latest_time.isoformat()}
    legs = detail.get('legs', [])
    if not legs or any(not isinstance(l.get('sequence'), int) or l['sequence'] <= 0 for l in legs) or len({l['sequence'] for l in legs}) != len(legs):
        return fail('Ordered shipment legs are missing or ambiguous.')
    legs = sorted(legs, key=lambda l: l['sequence'])
    if [leg['sequence'] for leg in legs] != list(range(1, len(legs) + 1)):
        return fail('Shipment leg sequence is incomplete.')
    # Match a confirmed departure and the independently retained actual leg departure.
    name = str(milestone.get('name', '')).strip().upper().replace(' ', '_')
    if not (name.startswith('DEPART_') or name.startswith('DEPARTED_')):
        return fail('The latest confirmed milestone does not establish a leg departure.')
    matches = [i for i, leg in enumerate(legs) if str(leg.get('from', '')).strip().casefold() == str(milestone.get('location', '')).strip().casefold() and iso(leg.get('actualDeparture')) == latest_time]
    if len(matches) != 1 or not milestone.get('location'):
        return fail('The confirmed departure cannot be linked uniquely to a leg and location.')
    index = matches[0]
    for i, prior in enumerate(legs[:index]):
        actual_arrival = iso(prior.get('actual'))
        if not actual_arrival or actual_arrival > latest_time or prior.get('to', '').strip().casefold() != legs[i + 1].get('from', '').strip().casefold():
            return fail('Earlier legs or their transitions are not confirmed complete.')
    remaining = legs[index:]
    if any(leg.get('actual') for leg in remaining):
        return fail('Completed legs after the selected milestone make the remaining journey ambiguous.')
    if not shipment.get('destination') or remaining[-1].get('to', '').strip().casefold() != shipment['destination'].strip().casefold():
        return fail('The final leg cannot be linked to the shipment destination.')
    if evidence is None or evidence.get('shipmentId') != shipment.get('id'):
        return fail('Unexpired external evidence for this shipment is unavailable.')
    if iso(evidence.get('scenarioTime')) != clock:
        return fail('External evidence does not match the scenario replay time.')
    traffic = evidence.get('traffic') or {}
    weather = evidence.get('weather') or {}
    result['traffic'] = {key: traffic.get(key) for key in ('status', 'provider', 'retrievedAt', 'travelTimeSeconds', 'limitation')}
    result['weather'].update({key: weather.get(key) for key in ('status', 'provider', 'kind', 'retrievedAt', 'validFrom', 'validTo', 'location', 'description')})
    result['weather']['numericalAdjustmentSeconds'] = None
    result['weather']['overlap'] = 'unknown'
    result['warnings'].append('Weather has no approved numerical adjustment; overlap with traffic is unknown.')
    result['warnings'].append('City coordinates and current route estimates are not verified facility positions or live tracking.')
    current = latest_time
    previous = None
    for leg in remaining:
        if previous and previous.get('to', '').strip().casefold() != leg.get('from', '').strip().casefold():
            return fail('A transition between remaining legs is missing or ambiguous.')
        if previous and iso(leg.get('plannedDeparture')) != current:
            return fail('The next leg departure or intervening transition is not established.')
        mode = str(leg.get('mode', '')).upper()
        if mode.startswith('ROAD'):
            retrieved = iso(traffic.get('retrievedAt'))
            if traffic.get('status') != 'available' or traffic.get('provider') != 'TomTom' or traffic.get('includesTraffic') is not True:
                return fail('An eligible traffic-aware TomTom road duration is unavailable.')
            geometry = traffic.get('routeGeometry')
            if traffic.get('routeGeometryVerified') is not True or not isinstance(geometry, list) or len(geometry) < 2:
                return fail('Verified shipment-route geometry is unavailable; an approximate point-to-point route is insufficient.')
            for point in geometry:
                if not isinstance(point, dict):
                    return fail('Verified shipment-route geometry is invalid.')
                lat, lon = point.get('latitude'), point.get('longitude')
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (lat, lon)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    return fail('Verified shipment-route geometry is invalid.')
            origin, dest = traffic.get('from') or {}, traffic.get('to') or {}
            leg_from, leg_to = leg.get('fromLocation') or {}, leg.get('toLocation') or {}
            if not all(isinstance(x, dict) and x.get('name') and isinstance(x.get('latitude'), (int, float)) and not isinstance(x.get('latitude'), bool) and isinstance(x.get('longitude'), (int, float)) and not isinstance(x.get('longitude'), bool) for x in (origin, dest, leg_from, leg_to)):
                return fail('Road route endpoints or their coordinates are unavailable.')
            if any((a.get('name'), a.get('latitude'), a.get('longitude')) != (b.get('name'), b.get('latitude'), b.get('longitude')) for a, b in ((origin, leg_from), (dest, leg_to))):
                return fail('Traffic evidence does not match the remaining road-leg endpoints.')
            if any((point['latitude'], point['longitude']) != (loc['latitude'], loc['longitude']) for point, loc in ((geometry[0], leg_from), (geometry[-1], leg_to))):
                return fail('Verified route geometry does not match the remaining road-leg endpoints.')
            if not retrieved or retrieved > now or now - retrieved > timedelta(minutes=10):
                return fail('Traffic evidence is missing, future-dated, or expired.')
            if current > retrieved:
                return fail('Current traffic cannot establish traffic at a future road departure.')
            if retrieved - current > timedelta(minutes=15) or abs((retrieved - clock).total_seconds()) > 900:
                return fail('Traffic retrieval is not sufficiently close to the confirmed departure and scenario time.')
            duration = traffic.get('travelTimeSeconds')
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
                return fail('A valid traffic-aware duration is unavailable.')
            source = 'TomTom traffic-aware current route calculation'
            result['assumptions'].append('Current route travel time is used once for the matching road leg; it is not added to a source ETA.')
            location = weather.get('location') or {}
            start, end = iso(weather.get('validFrom')), iso(weather.get('validTo'))
            key = lambda item: (item.get('name'), item.get('latitude'), item.get('longitude'))
            at_origin = isinstance(location, dict) and key(location) == key(leg_from)
            at_destination = isinstance(location, dict) and key(location) == key(leg_to)
            weather_time = current if at_origin else current + timedelta(seconds=duration) if at_destination else None
            weather_retrieved = iso(weather.get('retrievedAt'))
            matched = weather.get('status') == 'available' and weather.get('kind') == 'forecast' and weather_retrieved and weather_retrieved <= now and weather_time and start and end and start <= weather_time < end
            result['weather']['matchedToRoadLeg'] = bool(matched)
            result['weather']['matchPoint'] = 'departure' if matched and at_origin else 'arrival' if matched and at_destination else None
        else:
            planned_start, planned_end = iso(leg.get('plannedDeparture')), iso(leg.get('planned'))
            if not planned_start or not planned_end or planned_end <= planned_start:
                return fail('A valid planned departure and arrival duration is missing for a remaining non-road leg.')
            duration = (planned_end - planned_start).total_seconds()
            source = 'Workbook planned leg duration'
            result['assumptions'].append('The recorded planned duration is used for a remaining non-road leg; actual duration may differ.')
        finish = current + timedelta(seconds=duration)
        result['legs'].append({'sequence': leg['sequence'], 'from': leg.get('from'), 'to': leg.get('to'), 'mode': leg.get('mode'), 'start': current.isoformat(), 'durationSeconds': duration, 'arrival': finish.isoformat(), 'durationSource': source})
        current, previous = finish, leg
    # Require at least one independently verified road route; do not present a purely planned chain as enhanced.
    if not any(str(leg.get('mode', '')).upper().startswith('ROAD') for leg in remaining):
        return fail('No eligible remaining road leg is available for traffic assessment.')
    source = source_recommendation
    result['status'], result['arrival'] = 'Calculated', current.isoformat()
    if source.get('status') == 'Recommended' and source.get('scope') == 'DC_ARRIVAL' and source.get('destination') == shipment.get('destination'):
        reference = iso(source.get('arrival'))
        if reference:
            result['comparison'] = {'sourceArrival': source['arrival'], 'differenceSeconds': (current - reference).total_seconds(), 'scope': 'DC_ARRIVAL'}
    return result
