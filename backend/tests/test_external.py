import copy
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from backend.app import external
from backend.app.main import app
from backend.app.shipments import repository
from backend.app.recommendation import recommend


class ExternalEvidenceTests(unittest.TestCase):
    def setUp(self):
        external._provider_cache.clear()
        external._shipment_cache.clear()
        self.record = repository.get_shipment('0002000001')
        self.calls = []
        self.actual_client = httpx.Client

    def client(self, handler):
        transport = httpx.MockTransport(handler)
        return lambda **kwargs: self.actual_client(transport=transport, **kwargs)

    def test_us_weather_and_road_route(self):
        passage = datetime.fromisoformat(next(leg['estimated'] for leg in self.record['investigation']['legs'] if leg['mode'].startswith('ROAD')).replace('Z', '+00:00'))
        def handler(request):
            self.calls.append(request.url.host)
            if request.url.host == 'api.weather.gov' and request.url.path.startswith('/points/'):
                return httpx.Response(200, json={'properties': {'forecastHourly': 'https://api.weather.gov/gridpoints/X/1,1/forecast/hourly'}})
            if request.url.host == 'api.weather.gov':
                return httpx.Response(200, json={'properties': {'periods': [{'startTime': passage.isoformat(), 'endTime': (passage + timedelta(hours=1)).isoformat(), 'shortForecast': 'Cloudy', 'temperature': None, 'temperatureUnit': 'F'}]}})
            return httpx.Response(200, json={'routes': [{'summary': {'travelTimeInSeconds': 3600, 'noTrafficTravelTimeInSeconds': 3000}}]})
        with patch.object(external.httpx, 'Client', side_effect=self.client(handler)), patch.object(external, 'config', side_effect=lambda k: 'test-contact@example.org' if k == 'WEATHER_USER_AGENT' else 'test-key'):
            before = recommend(self.record['shipment'], self.record['investigation'])
            result = external.investigate_external('0002000001', self.record)
            self.assertEqual(result['weather']['provider'], 'NOAA NWS')
            self.assertTrue(result['weather']['passageMatched'])
            self.assertIsNone(result['weather']['temperature'])
            self.assertEqual(result['traffic']['provider'], 'TomTom')
            self.assertTrue(result['traffic']['includesTraffic'])
            self.assertEqual(result['traffic']['noTrafficTravelTimeSeconds'], 3000)
            self.assertEqual(result['scenarioTime'], self.record['investigation']['referenceTime'])
            self.assertIn('not historical', result['limitation'])
            self.assertEqual(before, recommend(self.record['shipment'], self.record['investigation']))
            self.assertEqual(external.investigate_external('0002000001', self.record), result)
            self.assertEqual(len(self.calls), 3)

    def test_non_us_met_forecast_and_outside_window(self):
        def handler(request):
            if request.url.host == 'api.weather.gov': return httpx.Response(404)
            return httpx.Response(200, json={'properties': {'timeseries': [{'time': '2030-01-01T00:00:00Z', 'data': {'instant': {'details': {}}}}, {'time': '2030-01-01T01:00:00Z', 'data': {'instant': {'details': {}}}}]}})
        with patch.object(external.httpx, 'Client', side_effect=self.client(handler)):
            result = external.weather({'latitude': 31.2304, 'longitude': 121.4737, 'name': 'Shanghai'}, '2026-12-14T00:00:00Z', 'example-contact@example.org')
        self.assertEqual(result['provider'], 'MET Norway')
        self.assertFalse(result['passageMatched'])
        self.assertIsNone(result['temperature'])
        self.assertIn('cannot be assessed', result['limitation'])

    def test_missing_leg_and_partial_timeout(self):
        empty = copy.deepcopy(self.record)
        empty['investigation']['legs'] = []
        result = external.investigate_external('missing', empty)
        self.assertEqual(result['weather']['status'], 'unavailable')
        self.assertEqual(result['traffic']['status'], 'unavailable')
        ocean = copy.deepcopy(self.record)
        ocean['investigation']['legs'] = [ocean['investigation']['legs'][0]]
        with patch.object(external, 'weather', return_value={'status': 'available'}), patch.object(external, 'traffic') as traffic:
            result = external.investigate_external('ocean', ocean)
            traffic.assert_not_called()
            self.assertEqual(result['traffic']['status'], 'unavailable')
        def timeout(request): raise httpx.ReadTimeout('private details', request=request)
        with patch.object(external.httpx, 'Client', side_effect=self.client(timeout)):
            result = external.weather({'latitude': 10, 'longitude': 20, 'name': 'test'}, '', 'contact@example.org')
            self.assertEqual(result['status'], 'unavailable')
            self.assertNotIn('private', str(result))

    def test_no_cross_shipment_cache_and_endpoint_not_found(self):
        self.assertIsNone(external.cached_evidence('other', self.record))
        with TestClient(app) as client:
            self.assertEqual(client.post('/api/shipments/nonexistent/external-evidence').status_code, 404)

    def test_detail_cache_lookup_uses_unmodified_shipment_record(self):
        seen = []
        with patch('backend.app.main.cached_evidence', side_effect=lambda identifier, record: seen.append(copy.deepcopy(record))), TestClient(app) as client:
            self.assertEqual(client.get('/api/shipments/0002000001').status_code, 200)
            self.assertNotIn('recommendation', seen[0])

    def test_changed_checkpoint_invalidates_shipment_cache_and_changes_route(self):
        record = copy.deepcopy(self.record)
        road = next(leg for leg in record['investigation']['legs'] if leg['mode'].startswith('ROAD'))
        road['actualDeparture'] = record['investigation']['referenceTime']
        road['status'] = 'IN_TRANSIT'
        point = {'name': 'Checkpoint', 'latitude': 37.0, 'longitude': -120.0}
        record['investigation']['milestones'] = [{'checkpointType': 'ROAD_CHECKPOINT', 'legSequence': road['sequence'], 'checkpointLocation': point, 'location': 'Checkpoint', 'actual': record['investigation']['referenceTime'], 'updated': record['investigation']['referenceTime'], 'source': 'MOCK', 'zone': 'UTC'}]
        with patch.object(external, 'now', return_value=external.iso(record['investigation']['referenceTime'])), patch.object(external, 'weather', return_value={'status': 'unavailable'}), patch.object(external, 'traffic', return_value={'status': 'available'}) as traffic:
            external.investigate_external('test', record)
            self.assertEqual(traffic.call_args.args[0]['fromLocation']['latitude'], 37.0)
            changed = copy.deepcopy(record)
            changed['investigation']['milestones'][0]['checkpointLocation']['latitude'] = 38.0
            self.assertIsNone(external.cached_evidence('test', changed))
            external.investigate_external('test', changed)
            self.assertEqual(traffic.call_args.args[0]['fromLocation']['latitude'], 38.0)
            self.assertEqual(traffic.call_count, 2)

    def test_incidents_not_claimed(self):
        # Incidents are intentionally not fetched or classified in this implementation.
        self.assertNotIn('incident', external.traffic.__code__.co_consts)


if __name__ == '__main__': unittest.main()
