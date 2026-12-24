import copy
import io
import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.shipments import JsonShipmentRepository, get_repository, repository


class ShipmentApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        with repository.path.open(encoding='utf-8') as file:
            self.bundle = json.load(file)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.close()

    def use_planned_only_fixture(self):
        record = repository.get_shipment('0001001599')
        record['shipment']['latestEta'] = ''
        record['investigation']['legs'] = []
        record['investigation']['referenceTime'] = ''
        record['investigation']['sourceEtas'] = [{'source': 'ECC', 'value': '2026-12-25', 'scope': 'Shipment destination', 'zone': 'date only', 'timeKind': 'PLANNED'}]
        class FixtureRepository:
            def get_shipment(self, identifier): return copy.deepcopy(record) if identifier == '0001001599' else None
            def list_shipments(self): return [record['shipment']]
        app.dependency_overrides[get_repository] = lambda: FixtureRepository()

    def test_health_list_detail_and_unknown(self):
        self.assertEqual(self.client.get('/health').json(), {'status': 'ok'})
        response = self.client.get('/api/shipments')
        self.assertEqual(response.status_code, 200)
        items = response.json()
        self.assertEqual(len(items), 10)
        self.assertEqual(len({item['id'] for item in items}), 10)
        self.assertTrue(all(isinstance(item['id'], str) and item['id'].startswith('0') for item in items))
        for item in (items[0], items[1]):
            result = self.client.get('/api/shipments/' + item['id']).json()
            self.assertEqual(result['shipment'], item)
            self.assertEqual(result['investigation'], self.bundle['investigations'][item['id']])
        self.assertEqual(self.client.get('/api/shipments/no-such-id').status_code, 404)
        self.use_planned_only_fixture()
        legacy = self.client.get('/api/shipments/0001001599').json()
        self.assertEqual(legacy['investigation']['legs'], [])
        self.assertEqual(legacy['shipment']['latestEta'], '')
        self.assertEqual(set(item['id'] for item in items), set(self.bundle['investigations']))

    def test_source_evidence_survives_api(self):
        for identifier, expected in self.bundle['investigations'].items():
            response = self.client.get('/api/shipments/' + identifier)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['investigation']['sourceEtas'], expected['sourceEtas'])
            rows = {row['source']: row for row in response.json()['investigation']['sourceEtas']}
            self.assertTrue(rows['JDA_DERIVED']['derived'])

    def test_historical_evidence_is_shipment_specific_and_separate(self):
        for identifier in ('0002000001', '0001001599'):
            response = self.client.get('/api/shipments/' + identifier)
            self.assertEqual(response.status_code, 200)
            data = response.json()
            history = data['historicalEvidence']
            self.assertEqual(history['matching']['origin'], data['shipment']['origin'])
            self.assertEqual(history['matching']['destination'], data['shipment']['destination'])
            self.assertEqual(history['asOf'], data['investigation']['referenceTime'])
            self.assertEqual(history['dataType'], 'synthetic historical data')
            self.assertEqual(data['recommendation']['method'], 'Rule-based')

    def test_recommendation_api_and_replay_time(self):
        supported = self.client.get('/api/shipments/0002000001').json()
        rec = supported['recommendation']
        self.assertEqual(rec['status'], 'Recommended')
        self.assertEqual(rec['referenceTime'], supported['investigation']['referenceTime'])
        self.assertEqual(len(rec['sourcesUsed']), 2)
        self.assertTrue(all(source['received'] for source in rec['sourcesUsed']))
        self.use_planned_only_fixture()
        legacy = self.client.get('/api/shipments/0001001599').json()['recommendation']
        self.assertEqual(legacy['status'], 'Unable to recommend')
        self.assertTrue(legacy['reasons'])
        self.assertIsNone(legacy['arrival'])
        self.assertTrue(legacy['plannedReference'])

    def test_invalid_and_missing_data_are_controlled(self):
        for content in ('invalid', '{}', json.dumps({'shipments': [{'id': 123}], 'investigations': {}})):
            with self.subTest(content=content), patch('pathlib.Path.open', return_value=io.StringIO(content)):
                response = self.client.get('/api/shipments')
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {'detail': 'Shipment data is unavailable.'})
        with patch('pathlib.Path.open', side_effect=OSError('private path')):
            response = self.client.get('/api/shipments/0001001599')
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private path', response.text)

    def test_replacement_is_read_on_next_request(self):
        updated = copy.deepcopy(self.bundle)
        updated['shipments'][0]['origin'] = 'Updated origin'
        with patch('pathlib.Path.open', side_effect=[io.StringIO(json.dumps(self.bundle)), io.StringIO(json.dumps(updated)), io.StringIO('{')]):
            self.assertNotEqual(self.client.get('/api/shipments').json()[0]['origin'], 'Updated origin')
            self.assertEqual(self.client.get('/api/shipments').json()[0]['origin'], 'Updated origin')
            self.assertEqual(self.client.get('/api/shipments').status_code, 503)

    def test_actual_atomic_replacement(self):
        paths = []
        try:
            for payload in (self.bundle, {**self.bundle, 'shipments': [{**self.bundle['shipments'][0], 'origin': 'Changed'}, *self.bundle['shipments'][1:]]}):
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=repository.path.parent, delete=False) as file:
                    paths.append(Path(file.name))
                    json.dump(payload, file)
            test_repo = JsonShipmentRepository(paths[0])
            app.dependency_overrides[get_repository] = lambda: test_repo
            self.assertNotEqual(self.client.get('/api/shipments').json()[0]['origin'], 'Changed')
            os.replace(paths[1], paths[0])
            self.assertEqual(self.client.get('/api/shipments').json()[0]['origin'], 'Changed')
        finally:
            for path in paths:
                path.unlink(missing_ok=True)

    def test_repository_dependency_can_be_replaced(self):
        class Empty:
            def list_shipments(self): return []
            def get_shipment(self, shipment_id): return None
        app.dependency_overrides[get_repository] = lambda: Empty()
        self.assertEqual(self.client.get('/api/shipments').json(), [])
        self.assertEqual(self.client.get('/api/shipments/example').status_code, 404)


if __name__ == '__main__':
    unittest.main()
