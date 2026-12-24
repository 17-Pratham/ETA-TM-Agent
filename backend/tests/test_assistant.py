import json
import unittest
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError, ReadTimeoutError, NoCredentialsError
from fastapi.testclient import TestClient
from backend.app.main import app


class AssistantApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client_mock = MagicMock()
        self.client_mock.converse.return_value = {'output': {'message': {'content': [{'text': 'Synthetic shipment evidence is incomplete.'}]}}, 'usage': {'inputTokens': 100, 'outputTokens': 20}}
        self.config = patch('backend.app.assistant.settings', return_value=('bedrock', 'us-east-1', 'example-model'))
        self.factory = patch('backend.app.assistant.boto3.client', return_value=self.client_mock)
        self.config.start()
        self.factory.start()

    def tearDown(self):
        self.config.stop()
        self.factory.stop()
        self.client.close()

    def post(self, shipment, **data):
        return self.client.post('/api/shipments/' + shipment + '/assistant', json={'message': 'Investigate this shipment', **data})

    def test_selected_evidence_and_separate_context(self):
        for identifier in ('0002000001', '0001001599'):
            response = self.post(identifier)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['shipmentId'], identifier)
            self.assertEqual(response.json()['usage']['inputTokens'], 100)
            args = self.client_mock.converse.call_args.kwargs
            evidence = json.loads(args['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(evidence['shipment']['id'], identifier)
            self.assertEqual(evidence['dataType'], 'synthetic')
            if identifier == '0001001599':
                self.assertEqual(evidence['recommendation']['status'], 'Unable to recommend')
                self.assertEqual(evidence['recommendation']['arrival'], None)
                self.assertFalse(next(x for x in evidence['sourceEtas'] if x['source'] == 'SAP_EM')['value'])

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

    def test_assistant_receives_only_successfully_retrieved_external_evidence(self):
        data = {'scenarioTime': '2026-12-14T06:00:00Z', 'requestedAt': '2026-12-23T00:00:00Z', 'limitation': 'Current demonstration only', 'weather': {'status': 'available', 'provider': 'NOAA NWS', 'retrievedAt': '2026-12-23T00:00:00Z'}, 'traffic': {'status': 'unavailable', 'reason': 'missing'}}
        with patch('backend.app.assistant.cached_evidence', return_value=data) as cached:
            response = self.post('0002000001')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(cached.call_args.args[0], '0002000001')
            payload = json.loads(self.client_mock.converse.call_args.kwargs['system'][1]['text'].split('\n', 1)[1])
            self.assertEqual(payload['externalEvidence']['weather']['provider'], 'NOAA NWS')
            self.assertNotIn('traffic', payload['externalEvidence'])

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

    def test_general_assistant_receives_current_unique_shipment_list_and_summary(self):
        response = self.client.post('/api/assistant', json={'message': 'How many shipments are active?', 'history': []})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['answer'], 'Synthetic shipment evidence is incomplete.')
        self.assertEqual(response.json()['usage']['inputTokens'], 100)
        args = self.client_mock.converse.call_args.kwargs
        evidence = json.loads(args['system'][1]['text'].split('\n', 1)[1])
        shipment_list = self.client.get('/api/shipments').json()
        self.assertEqual(evidence['shipmentCount'], len(shipment_list))
        self.assertEqual({item['id'] for item in evidence['shipments']}, {item['id'] for item in shipment_list})
        self.assertEqual(sum(evidence['countsByMode'].values()), len(shipment_list))
        self.assertEqual(sum(evidence['countsByArrivalStatus'].values()), len(shipment_list))
        self.assertEqual(args['messages'], [{'role': 'user', 'content': [{'text': 'How many shipments are active?'}]}])

    def test_general_assistant_accepts_unscoped_bounded_history(self):
        history = [{'role': 'user', 'content': 'Earlier question'}, {'role': 'assistant', 'content': 'Earlier answer'}]
        response = self.client.post('/api/assistant', json={'message': 'Show delayed shipments.', 'history': history})
        self.assertEqual(response.status_code, 200)
        messages = self.client_mock.converse.call_args.kwargs['messages']
        self.assertEqual([message['role'] for message in messages], ['user', 'assistant', 'user'])
        self.assertEqual(self.client.post('/api/assistant', json={'message': 'Question', 'history': history * 4}).status_code, 422)

    def test_unconfigured(self):
        with patch('backend.app.assistant.settings', return_value=('', '', '')):
            self.assertEqual(self.post('0002000001').status_code, 503)
            self.client_mock.converse.assert_not_called()


if __name__ == '__main__': unittest.main()
