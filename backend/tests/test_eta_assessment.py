import copy
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from backend.app.eta_assessment import assess
from backend.app.external import cached_evidence, _shipment_cache
from backend.app.shipments import repository


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, 16, 5, tzinfo=timezone.utc)
        self.clock = '2026-12-23T16:00:00Z'
        self.a = {'name': 'A', 'latitude': 1.0, 'longitude': 2.0}
        self.b = {'name': 'B', 'latitude': 3.0, 'longitude': 4.0}
        self.leg = {'sequence': 1, 'from': 'A', 'to': 'B', 'mode': 'ROAD', 'actual': '', 'actualDeparture': self.clock, 'plannedDeparture': self.clock, 'planned': '2026-12-23T17:00:00Z', 'fromLocation': self.a, 'toLocation': self.b}
        self.record = {'shipment': {'id': '0001', 'destination': 'B'}, 'investigation': {'referenceTime': self.clock, 'milestones': [{'name': 'DEPART_ORIGIN', 'location': 'A', 'actual': self.clock, 'zone': 'UTC'}], 'legs': [self.leg], 'sourceEtas': []}}
        self.evidence = {'shipmentId': '0001', 'scenarioTime': self.clock, 'traffic': {'status': 'available', 'provider': 'TomTom', 'includesTraffic': True, 'routeGeometryVerified': True, 'routeGeometry': [{'latitude': 1.0, 'longitude': 2.0}, {'latitude': 3.0, 'longitude': 4.0}], 'from': self.a, 'to': self.b, 'retrievedAt': '2026-12-23T16:02:00Z', 'travelTimeSeconds': 3600}, 'weather': {'status': 'available', 'provider': 'NOAA', 'kind': 'forecast', 'location': self.b, 'validFrom': '2026-12-23T17:00:00Z', 'validTo': '2026-12-23T18:00:00Z', 'retrievedAt': '2026-12-23T16:02:00Z'}}

    def result(self): return assess(self.record, self.evidence, self.now)

    def test_supported_road_and_no_double_count(self):
        result = self.result()
        self.assertEqual(result['status'], 'Calculated')
        self.assertEqual(result['arrival'], '2026-12-23T17:00:00+00:00')
        self.assertEqual(result['legs'][0]['durationSeconds'], 3600)
        self.assertEqual(result['weather']['overlap'], 'unknown')
        self.assertIsNone(result['weather']['numericalAdjustmentSeconds'])
        self.assertTrue(result['weather']['matchedToRoadLeg'])

    def test_same_event_code_and_location_id_preserves_both_reports(self):
        event = self.record['investigation']['milestones'][0]
        event.update(eventCode='DEPART_ORIGIN', locationId='AAA', source='Scenario', recordKind='scenario')
        self.record['investigation']['milestones'].append({**event, 'name': 'DEPART_ORIGIN - synthetic', 'location': 'AAA', 'source': 'EM', 'recordKind': 'EM'})
        result = self.result()
        self.assertEqual(result['status'], 'Calculated')
        self.assertEqual({report['source'] for report in result['latestMilestone']['reports']}, {'Scenario', 'EM'})

    def test_conflicting_codes_at_same_time_remain_ambiguous(self):
        event = self.record['investigation']['milestones'][0]
        event.update(eventCode='DEPART_ORIGIN', locationId='AAA')
        self.record['investigation']['milestones'].append({**event, 'eventCode': 'ARRIVE_PORT'})
        self.assertIn('ambiguous', self.result()['missing'][0])

    def test_comparison_uses_compatible_source_and_does_not_add_eta(self):
        rows = self.record['investigation']['sourceEtas']
        rows.extend([{'source': source, 'value': '2026-12-23T18:00:00Z', 'timeKind': 'ESTIMATED', 'scope': 'DC_ARRIVAL', 'received': '2026-12-23T15:59:00Z', 'zone': 'UTC', 'scenarioId': 'S', 'stale': False} for source in ('SAP_EM', 'FORWARDER')])
        result = self.result()
        self.assertEqual(result['arrival'], '2026-12-23T17:00:00+00:00')
        self.assertEqual(result['comparison']['differenceSeconds'], -3600)
        rows[0]['scope'] = 'PORT_ARRIVAL'
        rows[1]['scope'] = 'PORT_ARRIVAL'
        self.assertIsNone(self.result()['comparison'])

    def test_future_departure_with_current_traffic(self):
        self.evidence['traffic']['retrievedAt'] = '2026-12-23T15:59:00Z'
        result = self.result()
        self.assertEqual(result['status'], 'Unable to calculate')
        self.assertIn('future road departure', ' '.join(result['missing']))

    def test_outside_weather_and_no_false_overlap(self):
        self.evidence['weather']['validFrom'] = '2026-12-23T18:00:00Z'
        result = self.result()
        self.assertFalse(result['weather']['matchedToRoadLeg'])
        self.assertEqual(result['weather']['overlap'], 'unknown')
        self.assertIsNone(result['weather']['numericalAdjustmentSeconds'])

    def test_missing_geometry_departure_milestone_and_expired(self):
        cases = [('geometry', lambda: self.evidence['traffic'].pop('routeGeometry')), ('departure', lambda: self.leg.pop('actualDeparture')), ('milestone', lambda: self.record['investigation'].update(milestones=[])), ('expired', lambda: self.evidence['traffic'].update(retrievedAt='2026-12-23T15:00:00Z'))]
        for name, change in cases:
            with self.subTest(name=name):
                self.setUp(); change()
                self.assertEqual(self.result()['status'], 'Unable to calculate')
                self.assertTrue(self.result()['missing'])

    def test_missing_evidence_scope_and_utc(self):
        self.assertIsNone(assess(self.record, None, self.now)['arrival'])
        self.record['investigation']['milestones'][0]['zone'] = 'destination local'
        self.assertIsNone(self.result()['arrival'])
        self.setUp(); self.record['shipment']['destination'] = 'Different destination'
        self.assertIsNone(self.result()['arrival'])

    def test_two_shipments_isolation(self):
        other = copy.deepcopy(self.record); other['shipment']['id'] = '0002'
        self.assertIsNone(assess(other, self.evidence, self.now)['arrival'])
        legacy = repository.get_shipment('0001001599')
        self.assertEqual(assess(legacy, None, self.now)['status'], 'Unable to calculate')
        self.assertIsNone(cached_evidence('0002', other))

    def test_next_leg_requires_transition_and_duration(self):
        third = {'name': 'C', 'latitude': 5.0, 'longitude': 6.0}
        self.record['shipment']['destination'] = 'C'
        self.record['investigation']['legs'].append({'sequence': 2, 'from': 'B', 'to': 'C', 'mode': 'RAIL', 'plannedDeparture': '2026-12-23T17:00:00Z', 'planned': '2026-12-23T19:00:00Z', 'actual': '', 'fromLocation': self.b, 'toLocation': third})
        self.assertEqual(self.result()['arrival'], '2026-12-23T19:00:00+00:00')
        self.record['investigation']['legs'][1]['plannedDeparture'] = ''
        self.assertEqual(self.result()['status'], 'Unable to calculate')

    def test_weather_overlap_flags_do_not_create_adjustment(self):
        for flag in ('included', 'excluded', 'unknown'):
            self.evidence['weather']['overlap'] = flag
            result = self.result()
            self.assertEqual(result['weather']['overlap'], 'unknown')
            self.assertEqual(result['arrival'], '2026-12-23T17:00:00+00:00')


if __name__ == '__main__': unittest.main()
