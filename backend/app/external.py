"""Explicitly triggered, cached external point and road-route evidence."""
import hashlib
import json
import logging
import math
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import dotenv_values

# httpx INFO logging includes full URLs, which may contain a provider key.
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
_lock = threading.RLock()
_provider_cache = {}
_shipment_cache = {}


def now():
    return datetime.now(timezone.utc)


def iso(value):
    if not isinstance(value, str): return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except ValueError:
        return None


def config(name):
    return os.environ.get(name) or dotenv_values(Path(__file__).resolve().parents[1] / '.env').get(name) or ''


def _cached(key, minimum_seconds, fetch):
    with _lock:
        cached = _provider_cache.get(key)
        if cached and cached[0] > time.time():
            if cached[1] is None: raise ValueError('Provider temporarily unavailable')
            return cached[1]
        if len(_provider_cache) >= 256:
            # Do not evict unexpired entries and violate provider minimum intervals.
            for old in list(_provider_cache):
                if _provider_cache[old][0] <= time.time(): del _provider_cache[old]
            if len(_provider_cache) >= 256: raise ValueError('Provider cache limit reached')
        try:
            result, expires = fetch()
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError):
            _provider_cache[key] = (time.time() + minimum_seconds, None)
            raise
        _provider_cache[key] = (max(time.time() + minimum_seconds, expires), result)
        return result


def _expiry(response):
    try:
        return parsedate_to_datetime(response.headers.get('Expires', '')).timestamp()
    except (ValueError, TypeError, OverflowError):
        return 0


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def _string(value):
    return value if isinstance(value, str) else None


def weather(location, passage, user_agent):
    if not user_agent:
        return {'status': 'unavailable', 'reason': 'Weather provider identification is not configured.'}
    lat, lon = location['latitude'], location['longitude']
    lat, lon = round(lat, 4), round(lon, 4)
    def fetch():
        with httpx.Client(timeout=8.0, headers={'User-Agent': user_agent, 'Accept': 'application/geo+json'}, follow_redirects=False) as client:
            response = client.get(f'https://api.weather.gov/points/{lat},{lon}')
            if response.status_code == 404:
                response = client.get('https://api.met.no/weatherapi/locationforecast/2.0/compact', params={'lat': lat, 'lon': lon})
                response.raise_for_status()
                series = response.json()['properties']['timeseries']
                periods = []
                for index, item in enumerate(series):
                    start = item.get('time')
                    end = series[index + 1].get('time') if index + 1 < len(series) else None
                    details = item.get('data', {}).get('instant', {}).get('details', {})
                    periods.append({'start': start, 'end': end, 'description': item.get('data', {}).get('next_1_hours', {}).get('summary', {}).get('symbol_code'), 'temperature': details.get('air_temperature'), 'unit': '°C'})
                return {'provider': 'MET Norway', 'periods': periods, 'retrievedAt': now().isoformat()}, max(_expiry(response), time.time() + 10800)
            response.raise_for_status()
            url = response.json()['properties']['forecastHourly']
            parsed = urlparse(url)
            if parsed.scheme != 'https' or parsed.hostname != 'api.weather.gov' or parsed.username or parsed.password or parsed.port not in (None, 443):
                raise ValueError('Invalid weather forecast host')
            response = client.get(url)
            response.raise_for_status()
            periods = [{'start': p.get('startTime'), 'end': p.get('endTime'), 'description': p.get('shortForecast'), 'temperature': p.get('temperature'), 'unit': p.get('temperatureUnit')} for p in response.json()['properties']['periods']]
            return {'provider': 'NOAA NWS', 'periods': periods, 'retrievedAt': now().isoformat()}, _expiry(response)
    try:
        data = _cached(('weather', lat, lon), 10800, fetch)
        periods = data['periods']
        if not isinstance(periods, list) or not periods: raise ValueError('No forecast periods')
        at = iso(passage)
        match = next((p for p in periods if at and iso(p.get('start')) and iso(p.get('end')) and iso(p['start']) <= at < iso(p['end'])), None)
        chosen = match or periods[0]
        return {'status': 'available', 'provider': data['provider'], 'kind': 'forecast', 'location': location, 'retrievedAt': data['retrievedAt'], 'validFrom': chosen.get('start'), 'validTo': chosen.get('end'), 'expectedPassage': passage or None, 'passageMatched': bool(match), 'description': _string(chosen.get('description')), 'temperature': _number(chosen.get('temperature')), 'unit': _string(chosen.get('unit')), 'limitation': 'Current external forecast at an approximate location; it does not establish shipment impact or historical conditions.' if match else 'Current external demonstration forecast; passage time is missing or outside the forecast window, so shipment impact cannot be assessed.'}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return {'status': 'unavailable', 'reason': 'Weather data is unavailable for this location.'}


def traffic(leg, key):
    if not key: return {'status': 'unavailable', 'reason': 'Road traffic provider is not configured.'}
    start, end = leg['fromLocation'], leg['toLocation']
    def fetch():
        coords = f"{start['latitude']},{start['longitude']}:{end['latitude']},{end['longitude']}"
        with httpx.Client(timeout=8.0, follow_redirects=False) as client:
            response = client.get(f'https://api.tomtom.com/routing/1/calculateRoute/{coords}/json', params={'key': key, 'traffic': 'true', 'routeType': 'fastest', 'travelMode': 'truck', 'computeTravelTimeFor': 'all'})
            response.raise_for_status()
            summary = response.json()['routes'][0]['summary']
            duration = _number(summary.get('travelTimeInSeconds'))
            baseline = _number(summary.get('noTrafficTravelTimeInSeconds'))
            duration = duration if duration is not None and duration > 0 else None
            baseline = baseline if duration is not None and baseline is not None and baseline >= 0 else None
            return {'travelTimeSeconds': duration, 'noTrafficTravelTimeSeconds': baseline, 'retrievedAt': now().isoformat()}, 0
    try:
        result = _cached(('tomtom', start['latitude'], start['longitude'], end['latitude'], end['longitude'], hashlib.sha256(key.encode()).hexdigest()), 600, fetch)
        return {'status': 'available', 'provider': 'TomTom', 'kind': 'current route calculation', 'from': start, 'to': end, 'retrievedAt': result['retrievedAt'], 'travelTimeSeconds': result['travelTimeSeconds'], 'noTrafficTravelTimeSeconds': result.get('noTrafficTravelTimeSeconds'), 'includesTraffic': True, 'limitation': 'Approximate point-to-point road route, not vehicle tracking or a verified shipment route; current traffic does not establish an effect on the synthetic shipment.'}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return {'status': 'unavailable', 'reason': 'Road traffic data is unavailable for this segment.'}


def _fingerprint(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def cached_evidence(shipment_id, record):
    with _lock:
        cached = _shipment_cache.get(shipment_id)
        if cached and cached[0] > time.time() and cached[1] == _fingerprint(record):
            return cached[2]
    return None


def valid_location(value):
    if not isinstance(value, dict):
        return False
    lat, lon = _number(value.get('latitude')), _number(value.get('longitude'))
    return lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180


def investigate_external(shipment_id, record):
    from .checkpoint import road_checkpoint
    with _lock:
        cached = cached_evidence(shipment_id, record)
        if cached: return cached
        detail = record['investigation']
        legs = [leg for leg in detail.get('legs', []) if not leg.get('actual') and leg.get('status', '').upper() not in ('COMPLETE', 'COMPLETED', 'DELIVERED')]
        points = [leg for leg in legs if valid_location(leg.get('toLocation'))]
        roads = [leg for leg in legs if leg.get('mode', '').upper().startswith('ROAD') and valid_location(leg.get('fromLocation')) and valid_location(leg.get('toLocation'))]
        point = roads[0] if roads else points[0] if points else None
        weather_result = weather(point['toLocation'], point.get('estimated', ''), config('WEATHER_USER_AGENT')) if point else {'status': 'unavailable', 'reason': 'No remaining leg with destination coordinates is available.'}
        route_leg = roads[0] if roads else None
        checkpoint = road_checkpoint(record, route_leg) if route_leg else None
        reason = 'No remaining road leg with both endpoint coordinates is available.'
        if route_leg and route_leg.get('actualDeparture'):
            clock = iso(detail.get('referenceTime'))
            reported = iso(checkpoint['time']) if checkpoint else None
            received = iso(checkpoint['received']) if checkpoint else None
            departure = iso(route_leg.get('actualDeparture'))
            query_time = now()
            if checkpoint and clock and reported and received and departure and departure <= reported <= query_time and received <= query_time and clock - reported <= timedelta(minutes=30) and abs((query_time - clock).total_seconds()) <= 1800:
                route_leg = {**route_leg, 'fromLocation': checkpoint['location']}
            else:
                route_leg = None
                reason = 'A recent, linked synthetic checkpoint is unavailable for the departed road leg.'
        traffic_result = traffic(route_leg, config('TOMTOM_API_KEY')) if route_leg else {'status': 'unavailable', 'reason': reason}
        expiry = time.time() + 600
        result = {'expiresAt': datetime.fromtimestamp(expiry, timezone.utc).isoformat(), 'shipmentId': shipment_id, 'scenarioTime': detail.get('referenceTime') or None, 'requestedAt': now().isoformat(), 'weather': weather_result, 'traffic': traffic_result, 'limitation': 'External evidence is current, location-based demonstration data, not historical replay evidence or proof of shipment impact.'}
        _shipment_cache[shipment_id] = (expiry, _fingerprint(record), result)
        return result
