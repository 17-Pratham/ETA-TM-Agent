import copy
import unittest
from unittest.mock import MagicMock, patch
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
import openpyxl
from refresh_demo import update_workbook, unchanged_rows
from generate_active import DEFAULT_INPUT
from convert_shipments import build
from convert_investigations import create_details


class DemoRefreshTests(unittest.TestCase):
    def setUp(self): self.book = openpyxl.load_workbook(DEFAULT_INPUT)
    def tearDown(self): self.book.close()

    def test_refresh_isolated_and_repeatable(self):
        other_before = [tuple(c.value for c in row) for row in self.book['Shipment_Legs'] if any(c.value == '0002000002' for c in row)]
        now = datetime.now(timezone.utc).replace(microsecond=0)
        for when in (now, now + timedelta(minutes=1)):
            clock, depart, arrival = update_workbook(self.book, '0002000001', when, 20)
            self.assertEqual(depart - clock, timedelta(minutes=20))
            self.assertEqual(arrival - depart, timedelta(hours=6))
            shipments = build(self.book)
            self.assertEqual(len(shipments), 10)
            details = create_details(self.book)['0002000001']
            legs = details['legs']
            self.assertTrue(all(leg['actual'] for leg in legs[:2]))
            self.assertEqual(legs[2]['status'], 'PENDING')
            self.assertEqual(legs[2]['actualDeparture'], '')
            self.assertEqual(legs[2]['plannedDeparture'], depart.isoformat()+'Z')
            self.assertTrue(all('approximate' in leg['toLocation']['provenance'].lower() for leg in legs))
            self.assertFalse(any(m['actual'] and m['location'] == legs[2]['from'] and m['name'].upper().startswith('DEPART') for m in details['milestones']))
            self.assertTrue(all(x['value'] for x in details['sourceEtas']))
        other_after = [tuple(c.value for c in row) for row in self.book['Shipment_Legs'] if any(c.value == '0002000002' for c in row)]
        self.assertEqual(other_before, other_after)

    def test_generated_data_qualifies_with_mock_evidence_and_rejects_departed(self):
        from backend.app.poc_eta import poc_assess
        from backend.app.eta_assessment import assess
        now = datetime.now(timezone.utc).replace(second=37, microsecond=0)
        clock, departure, arrival = update_workbook(self.book, '0002000001', now, 20)
        shipment = next(s for s in build(self.book) if s['id'] == '0002000001')
        details = create_details(self.book)['0002000001']
        road = details['legs'][2]
        evidence = {'shipmentId': shipment['id'], 'scenarioTime': details['referenceTime'], 'expiresAt': (now + timedelta(minutes=10)).isoformat(), 'traffic': {'status': 'available', 'provider': 'TomTom', 'includesTraffic': True, 'from': road['fromLocation'], 'to': road['toLocation'], 'retrievedAt': (now + timedelta(seconds=10)).isoformat(), 'travelTimeSeconds': 14400}, 'weather': {'status': 'unavailable'}}
        record = {'shipment': shipment, 'investigation': details}
        strict = assess(record, evidence, now + timedelta(seconds=20))
        self.assertEqual(len(strict['latestMilestone']['reports']), 2)
        self.assertNotIn('ambiguous', ' '.join(strict['missing']))
        self.assertIn('does not establish a leg departure', strict['missing'][0])
        result = poc_assess(record, evidence, now + timedelta(seconds=20), True)
        self.assertEqual(result['status'], 'Calculated', result['missing'])
        self.assertEqual(result['arrivalScope'], 'ROAD_LEG_ARRIVAL')
        self.assertIsNone(result['weatherAdjustmentSeconds'])
        self.assertEqual(result['weatherTrafficOverlap'], 'unknown')
        from backend.app.assistant import AssistantRequest, investigate
        client = MagicMock()
        client.converse.return_value = {'output': {'message': {'content': [{'text': 'Illustrative road-leg arrival.'}]}}}
        with patch('backend.app.assistant.settings', return_value=('bedrock', 'us-east-1', 'mock-model')), patch('backend.app.assistant.cached_evidence', return_value=evidence), patch('backend.app.assistant.poc_assess', side_effect=lambda record, external: poc_assess(record, external, now + timedelta(seconds=20), True)):
            response = investigate(shipment['id'], record, AssistantRequest(message='Investigate'), client_factory=lambda region: client)
        self.assertEqual(response['evidence']['etaResult']['arrival'], result['arrival'])
        self.assertEqual(response['evidence']['etaResult']['scope'], 'ROAD_LEG_ARRIVAL')
        client.converse.assert_called_once()
        road['actualDeparture'] = clock.isoformat() + 'Z'
        self.assertEqual(poc_assess(record, evidence, now + timedelta(seconds=20), True)['status'], 'Unable to calculate')

    def test_saved_workbook_preserves_unrelated_rows(self):
        before = unchanged_rows(self.book, '0002000001', 'SC01')
        self.book.iso_dates = True
        update_workbook(self.book, '0002000001', datetime.now(timezone.utc), 20)
        with tempfile.NamedTemporaryFile(dir=DEFAULT_INPUT.parent, suffix='.xlsx', delete=False) as file:
            path = Path(file.name)
        try:
            self.book.save(path)
            staged = openpyxl.load_workbook(path, read_only=True, data_only=True)
            try:
                self.assertEqual(unchanged_rows(staged, '0002000001', 'SC01'), before)
                self.assertEqual(len(build(staged)), 10)
                self.assertEqual(len(create_details(staged)['0002000002']['legs']), 3)
            finally:
                staged.close()
        finally:
            path.unlink(missing_ok=True)

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError): update_workbook(self.book, '0002000001', datetime.now(timezone.utc), 26)
        with self.assertRaises(ValueError): update_workbook(self.book, '0002999999', datetime.now(timezone.utc), 20)


if __name__ == '__main__': unittest.main()
