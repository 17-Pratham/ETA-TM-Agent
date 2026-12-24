import copy
import unittest
from datetime import datetime, timezone
from backend.app.poc_eta import poc_assess


class PocEtaTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, 16, 2, tzinfo=timezone.utc)
        self.start = {'name': 'A', 'latitude': 1.0, 'longitude': 2.0}
        self.end = {'name': 'B', 'latitude': 3.0, 'longitude': 4.0}
        self.leg = {'sequence': 1, 'from': 'A', 'to': 'B', 'mode': 'ROAD', 'status': 'PENDING', 'actual': '', 'actualDeparture': '', 'plannedDeparture': '2026-12-23T16:10:00Z', 'fromLocation': self.start, 'toLocation': self.end}
        self.record = {'shipment': {'id': '0001', 'destination': 'B'}, 'investigation': {'referenceTime': '2026-12-23T16:00:00Z', 'legs': [self.leg]}}
        self.evidence = {'shipmentId': '0001', 'scenarioTime': '2026-12-23T16:00:00Z', 'expiresAt': '2026-12-23T16:11:00Z', 'traffic': {'status': 'available', 'provider': 'TomTom', 'includesTraffic': True, 'from': self.start, 'to': self.end, 'retrievedAt': '2026-12-23T16:01:00Z', 'travelTimeSeconds': 1800, 'noTrafficTravelTimeSeconds': 1200}, 'weather': {'status': 'available', 'provider': 'NOAA', 'kind': 'forecast', 'location': self.end, 'description': 'Clear', 'retrievedAt': '2026-12-23T16:01:00Z', 'validFrom': '2026-12-23T16:30:00Z', 'validTo': '2026-12-23T17:30:00Z'}}

    def run_assessment(self, allow=True): return poc_assess(self.record, self.evidence, self.now, allow)

    def test_eligible_and_clear(self):
        result = self.run_assessment()
        self.assertEqual(result['status'], 'Calculated')
        self.assertEqual(result['arrival'], '2026-12-23T16:40:00+00:00')
        self.assertEqual(result['arrivalScope'], 'ROAD_LEG_ARRIVAL')
        self.assertEqual(result['route']['noTrafficTravelTimeSeconds'], 1200)
        self.assertEqual(result['weather']['description'], 'Clear')
        self.assertIn('matches', result['weather']['relevance'])
        self.assertTrue(any('proxy' in x for x in result['warnings']))
        self.assertEqual(result['weatherTrafficOverlap'], 'unknown')
        self.assertIsNone(result['weatherAdjustmentSeconds'])

    def test_rain_no_invented_delay(self):
        self.evidence['weather']['description'] = 'Heavy rain'
        result = self.run_assessment()
        self.assertEqual(result['arrival'], '2026-12-23T16:40:00+00:00')
        self.assertEqual(result['weather']['description'], 'Heavy rain')
        self.assertTrue(any('no weather-related cause' in w for w in result['warnings']))

    def test_proxy_is_explicitly_opt_in(self):
        self.assertIn('disabled', self.run_assessment(False)['missing'][0])

    def test_missing_or_wrong_inputs(self):
        for change in ('weather', 'traffic', 'route', 'departure', 'expired', 'shipment'):
            with self.subTest(change=change):
                self.setUp()
                if change == 'weather':
                    self.evidence['weather'] = {'status': 'unavailable'}
                    self.assertEqual(self.run_assessment()['status'], 'Calculated')
                    self.assertTrue(self.run_assessment()['warnings'])
                    continue
                if change == 'traffic': self.evidence['traffic']['status'] = 'unavailable'
                if change == 'route': self.evidence['traffic']['to'] = {'name': 'Other', 'latitude': 4, 'longitude': 5}
                if change == 'departure': self.leg['plannedDeparture'] = ''
                if change == 'expired': self.evidence['expiresAt'] = '2026-12-23T16:01:00Z'
                if change == 'shipment': self.evidence['shipmentId'] = '0002'
                self.assertEqual(self.run_assessment()['status'], 'Unable to calculate')

    def test_already_departed(self):
        self.leg['actualDeparture'] = '2026-12-23T15:00:00Z'
        self.assertIn('current position', self.run_assessment()['missing'][0])

    def test_weather_outside_window(self):
        self.evidence['weather']['validFrom'] = '2026-12-23T19:00:00Z'
        self.assertEqual(self.run_assessment()['weather']['relevance'], 'Not established')

    def test_road_leg_not_final(self):
        self.record['shipment']['destination'] = 'C'
        self.record['investigation']['legs'].append({'sequence': 2, 'mode': 'RAIL', 'from': 'B', 'to': 'C'})
        result = self.run_assessment()
        self.assertEqual(result['arrivalScope'], 'ROAD_LEG_ARRIVAL')
        self.assertTrue(any('road-leg arrival only' in w for w in result['warnings']))

    def test_other_shipment_can_be_calculated_without_hardcoding(self):
        other = copy.deepcopy(self.record)
        evidence = copy.deepcopy(self.evidence)
        other['shipment']['id'] = evidence['shipmentId'] = '0002'
        self.assertEqual(poc_assess(other, evidence, self.now, True)['status'], 'Calculated')

    def test_confirmed_departure_cannot_use_full_route(self):
        self.record['investigation']['milestones'] = [{'name': 'DEPART_ORIGIN', 'location': 'A', 'actual': '2026-12-23T15:50:00Z', 'zone': 'UTC'}]
        result = self.run_assessment()
        self.assertIn('current position', result['missing'][0])
        self.assertEqual(result['route']['provider'], 'TomTom')

    def test_prior_unfinished_and_isolation(self):
        other = copy.deepcopy(self.record); other['shipment']['id'] = '0002'
        self.assertEqual(poc_assess(other, self.evidence, self.now, True)['status'], 'Unable to calculate')
        self.leg['sequence'] = 2
        self.record['investigation']['legs'].insert(0, {'sequence': 1, 'mode': 'OCEAN', 'to': 'A', 'actual': ''})
        self.assertIn('Earlier legs', self.run_assessment()['missing'][0])


if __name__ == '__main__': unittest.main()
