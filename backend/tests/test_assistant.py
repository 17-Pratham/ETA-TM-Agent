import json
import unittest
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError, ReadTimeoutError, NoCredentialsError
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.assistant import select_eta, format_investigation


class EtaSelectionTests(unittest.TestCase):
    def test_calculation_then_source_fallback_then_missing(self):
        shipment = {'destination': 'DC'}
        source = {'status': 'Recommended', 'arrival': '2026-12-25T00:00:00Z', 'scope': 'DC_ARRIVAL', 'destination': 'DC', 'sourcesUsed': [{'source': 'SAP_EM', 'received': '2026-12-24T00:00:00Z'}]}
        missing = {'status': 'Unable to calculate', 'missing': ['No route'], 'arrival': None}
        leg = {'status': 'Calculated', 'arrival': '2026-12-24T12:00:00Z', 'arrivalScope': 'ROAD_LEG_ARRIVAL', 'roadLeg': {'to': 'Port'}}
        self.assertEqual(select_eta(shipment, source, missing, leg)['scope'], 'ROAD_LEG_ARRIVAL')
        result = select_eta(shipment, source, missing, missing)
        self.assertEqual(result['label'], 'Latest reported ETA')
        self.assertEqual(result['sources'][0]['source'], 'SAP_EM')
        self.assertEqual(select_eta(shipment, {'status': 'Unable to recommend'}, missing, missing)['label'], 'ETA not available yet')

    def test_summary_uses_supplied_weather_and_traffic_without_adding_delay(self):
        for condition in ('Clear', 'Heavy rain'):
            with self.subTest(condition=condition):
                evidence = {'etaResult': {'label': 'Illustrative road-leg arrival', 'arrival': '2026-12-23T16:40:00+00:00', 'scope': 'ROAD_LEG_ARRIVAL', 'destination': 'B', 'details': {'start': {'kind': 'Planned', 'time': '2026-12-23T16:10:00Z'}, 'roadLeg': {'from': 'A', 'to': 'B'}, 'route': {'travelTimeSeconds': 1800}, 'warnings': ['Current traffic is an illustrative proxy for future departure.']}}, 'externalEvidence': {'weather': {'status': 'available', 'provider': 'NOAA', 'kind': 'forecast', 'location': {'name': 'B'}, 'description': condition, 'retrievedAt': '2026-12-23T16:01:00Z', 'validFrom': '2026-12-23T16:30:00Z', 'validTo': '2026-12-23T17:30:00Z'}, 'traffic': {'status': 'available', 'provider': 'TomTom', 'retrievedAt': '2026-12-23T16:01:00Z', 'travelTimeSeconds': 1800}}}
                summary = format_investigation(evidence)
                self.assertIn(condition, summary)
                self.assertIn('16:40:00', summary)
                self.assertIn('1800 seconds, used once', summary)
                self.assertIn('not assigned delay minutes', summary)
                self.assertIn('illustrative proxy', summary)
                evidence['externalEvidence']['weather']['passageMatched'] = True
                matched = format_investigation(evidence)
                self.assertEqual('may pose a journey risk' in matched, condition == 'Heavy rain')

    def test_missing_eta_and_provider_failure_are_explained(self):
        summary = format_investigation({'etaResult': {'label': 'ETA not available yet', 'arrival': None, 'reasons': ['No eligible estimate'], 'calculationLimitations': {'poc': ['Current position unknown']}}, 'externalEvidence': {'weather': {'status': 'unavailable', 'reason': 'Provider unavailable'}, 'traffic': {'status': 'unavailable', 'reason': 'No road leg'}}})
        for phrase in ('ETA not available yet', 'No eligible estimate', 'Current position unknown', 'Provider unavailable', 'No road leg'):
            self.assertIn(phrase, summary)


class AssistantApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client_mock = MagicMock()
        self.client_mock.converse.return_value = {'output': {'message': {'content': [{'text': 'Synthetic shipment evidence is incomplete.'}]}}, 'usage': {'inputTokens': 100, 'outputTokens': 20}}
        self.config = patch('backend.app.assistant.settings', return_value=('bedrock', 'us-east-1', 'example-model'))
        self.factory = patch('backend.app.assistant.boto3.client', return_value=self.client_mock)
        self.external = patch('backend.app.assistant.investigate_external', return_value={'weather': {'status': 'unavailable', 'reason': 'mocked'}, 'traffic': {'status': 'unavailable', 'reason': 'mocked'}})
        self.config.start()
        self.factory.start()
        self.external_mock = self.external.start()

    def tearDown(self):
        self.config.stop()
        self.factory.stop()
        self.external.stop()
        self.client.close()

    def post(self, shipment, **data):
        return self.client.post('/api/shipments/' + shipment + '/assistant', json={'message': 'Investigate this shipment', **data})

    def test_selected_evidence_and_separate_context(self):
        for identifier in ('0002000001', '0001001599'):
            response = self.post(identifier)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['shipmentId'], identifier)
            self.assertEqual(response.json()['usage']['inputTokens'], 100)
            self.assertEqual(response.json()['answer'], 'Synthetic shipment evidence is incomplete.')
            self.assertIn('etaResult', response.json()['evidence'])
            self.assertIn('Weather:', response.json()['evidenceText'])
            self.assertNotIn('Assistant explanation', response.json()['answer'])
            args = self.client_mock.converse.call_args.kwargs
            evidence = json.loads(args['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(evidence['shipment']['id'], identifier)
            self.assertEqual(evidence['dataType'], 'synthetic')
            if identifier == '0001001599':
                self.assertEqual(evidence['sourceEtas'], response.json()['evidence']['sourceEtas'])

    def test_unknown_and_cross_shipment_history(self):
        self.assertEqual(self.post('unknown').status_code, 404)
        response = self.post('0002000001', history=[{'shipmentId': '0002000002', 'role': 'user', 'content': 'Previous'}])
        self.assertEqual(response.status_code, 400)
        self.client_mock.converse.assert_not_called()

    def test_follow_up_is_bounded_and_labeled(self):
        history = [{'shipmentId': '0002000001', 'role': 'user', 'content': 'Earlier question'}, {'shipmentId': '0002000001', 'role': 'assistant', 'content': 'Earlier answer'}]
        response = self.post('0002000001', history=history)
        self.assertEqual(response.status_code, 200)
        messages = self.client_mock.converse.call_args.kwargs['messages']
        self.assertEqual([m['role'] for m in messages], ['user', 'assistant', 'user'])
        self.assertEqual(self.post('0002000001', history=history * 4).status_code, 422)

    def test_provider_failures_are_sanitized(self):
        errors = [NoCredentialsError(), ReadTimeoutError(endpoint_url='https://example.invalid', error='secret-value'), ClientError({'Error': {'Code': 'AccessDeniedException', 'Message': 'secret-value'}}, 'Converse'), ClientError({'Error': {'Code': 'ThrottlingException', 'Message': 'secret-value'}}, 'Converse')]
        for error in errors:
            with self.subTest(type=type(error).__name__):
                self.client_mock.converse.side_effect = error
                response = self.post('0002000001')
                self.assertEqual(response.status_code, 503)
                self.assertNotIn('secret-value', response.text)
        self.client_mock.converse.side_effect = None
        self.client_mock.converse.return_value = {'output': {'message': {'content': []}}}
        self.assertEqual(self.post('0002000001').status_code, 503)

    def test_assistant_receives_successful_and_failed_external_checks(self):
        data = {'scenarioTime': '2026-12-14T06:00:00Z', 'requestedAt': '2026-12-23T00:00:00Z', 'limitation': 'Current demonstration only', 'weather': {'status': 'available', 'provider': 'NOAA NWS', 'retrievedAt': '2026-12-23T00:00:00Z'}, 'traffic': {'status': 'unavailable', 'reason': 'missing'}}
        with patch('backend.app.assistant.cached_evidence', return_value=data) as cached:
            response = self.post('0002000001')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(cached.call_args.args[0], '0002000001')
            payload = json.loads(self.client_mock.converse.call_args.kwargs['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(payload['externalEvidence']['weather']['provider'], 'NOAA NWS')
            self.assertEqual(payload['externalEvidence']['traffic']['reason'], 'missing')

    def test_provenance_is_available_separately_from_model_answer(self):
        data = {'weather': {'status': 'available', 'provider': 'NOAA', 'kind': 'forecast', 'description': 'Clear', 'location': {'name': 'Port'}}, 'traffic': {'status': 'available', 'provider': 'TomTom', 'from': {'name': 'A'}, 'to': {'name': 'B'}, 'travelTimeSeconds': 1800}}
        with patch('backend.app.assistant.cached_evidence', return_value=data):
            result = self.post('0002000001').json()
        self.assertEqual(result['answer'], 'Synthetic shipment evidence is incomplete.')
        self.assertIn('TomTom', result['evidenceText'])
        self.assertIn('A to B', result['evidenceText'])
        self.assertIn('Clear', result['evidenceText'])
        self.assertNotIn('TomTom', result['answer'])

    def test_automatically_checks_evidence_when_cache_is_empty(self):
        with patch('backend.app.assistant.cached_evidence', return_value=None):
            self.assertEqual(self.post('0002000001').status_code, 200)
        self.assertEqual(self.external_mock.call_args.args[0], '0002000001')

    def test_cached_evidence_avoids_new_check(self):
        with patch('backend.app.assistant.cached_evidence', return_value={'weather': {'status': 'unavailable'}, 'traffic': {'status': 'unavailable'}}):
            self.assertEqual(self.post('0002000001').status_code, 200)
        self.external_mock.assert_not_called()

    def test_historical_evidence_is_passed_to_model_and_returned(self):
        history = {'status': 'available', 'dataType': 'synthetic historical data', 'sampleSize': 7, 'asOf': '2026-12-24T00:00:00Z', 'metrics': {'medianTransitCalendarDays': 8, 'lateCount': 2, 'latePercent': 28.6, 'medianLateCalendarDays': 1}}
        with patch('backend.app.assistant.historical_evidence', return_value=history):
            response = self.post('0002000001')
        payload = json.loads(self.client_mock.converse.call_args.kwargs['system'][1]['text'].split('\n', 1)[1])
        self.assertEqual(payload['historicalEvidence'], history)
        self.assertEqual(response.json()['evidence']['historicalEvidence'], history)
        self.assertIn('Synthetic historical data', response.json()['evidenceText'])

    def test_assistant_uses_backend_assessment(self):
        with patch('backend.app.assistant.assess', return_value={'status': 'Unable to calculate', 'arrival': None, 'missing': ['No verified geometry']}) as assessment:
            response = self.post('0002000001')
            self.assertEqual(response.status_code, 200)
            payload = json.loads(self.client_mock.converse.call_args.kwargs['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(payload['etaAssessment'], assessment.return_value)
            self.assertEqual(payload['etaAssessment']['arrival'], None)

    def test_assistant_receives_poc_result_without_invention(self):
        expected = {'status': 'Unable to calculate', 'arrival': None, 'missing': ['No current position']}
        with patch('backend.app.assistant.poc_assess', return_value=expected):
            response = self.post('0002000001')
            self.assertEqual(response.status_code, 200)
            payload = json.loads(self.client_mock.converse.call_args.kwargs['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(payload['pocAssessment'], expected)
            self.assertIsNone(payload['pocAssessment']['arrival'])

    def test_unconfigured(self):
        with patch('backend.app.assistant.settings', return_value=('', '', '')):
            self.assertEqual(self.post('0002000001').status_code, 503)
            self.client_mock.converse.assert_not_called()


if __name__ == '__main__': unittest.main()
