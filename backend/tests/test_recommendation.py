import copy
import json
import unittest
from pathlib import Path
from datetime import datetime, timedelta

from backend.app.recommendation import recommend


class RecommendationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[2] / 'frontend/src/features/shipments/data/active-shipments.json'
        cls.bundle = json.loads(path.read_text(encoding='utf8'))

    def setUp(self):
        self.shipment = next(s for s in self.bundle['shipments'] if s['id'] == '0002000001')
        self.detail = copy.deepcopy(self.bundle['investigations'][self.shipment['id']])
        self.rows = {row['source']: row for row in self.detail['sourceEtas']}
        self.clock = datetime.fromisoformat(self.detail['referenceTime'].replace('Z', '+00:00'))
        self.fmt = lambda d: d.isoformat().replace('+00:00', 'Z')

    def test_matching_estimates_and_actual_milestone(self):
        result = recommend(self.shipment, self.detail)
        self.assertEqual(result['status'], 'Recommended')
        self.assertEqual(result['arrival'], self.rows['SAP_EM']['value'])
        self.assertEqual(len(result['sourcesUsed']), 2)
        self.assertEqual(result['referenceTime'], self.detail['referenceTime'])
        self.assertTrue(result['confirmedMilestone']['actual'])
        self.assertEqual(result['method'], 'Rule-based')

    def test_conflict_between_recent_sources_is_unresolved(self):
        self.rows['FORWARDER']['value'] = self.fmt(self.clock + timedelta(days=2))
        self.rows['FORWARDER']['received'] = self.fmt(self.clock - timedelta(minutes=30))
        result = recommend(self.shipment, self.detail)
        self.assertIsNone(result['arrival'])
        self.assertIn('conflict', result['reasons'][0])

    def test_fresh_source_wins_over_stale_conflict(self):
        self.rows['FORWARDER']['value'] = self.fmt(self.clock + timedelta(days=2))
        self.rows['SAP_EM']['received'] = self.fmt(self.clock - timedelta(days=3))
        self.rows['SAP_EM']['stale'] = True
        result = recommend(self.shipment, self.detail)
        self.assertEqual(result['arrival'], self.rows['FORWARDER']['value'])
        self.assertEqual([r['source'] for r in result['sourcesUsed']], ['FORWARDER'])
        self.assertTrue(any('stale' in x for x in result['warnings']))

    def test_missing_source_and_port_are_not_compared(self):
        self.rows['SAP_EM']['scope'] = 'PORT_ARRIVAL'
        result = recommend(self.shipment, self.detail)
        self.assertEqual([s['source'] for s in result['sourcesUsed']], ['FORWARDER'])
        self.assertTrue(any('scope' in w for w in result['warnings']))
        self.rows['FORWARDER']['value'] = ''
        self.assertEqual(recommend(self.shipment, self.detail)['status'], 'Unable to recommend')

    def test_ambiguous_timezone_scope_tie_and_replay(self):
        self.rows['SAP_EM']['zone'] = 'destination local'
        self.rows['FORWARDER']['scope'] = ''
        self.assertIsNone(recommend(self.shipment, self.detail)['arrival'])
        self.rows['SAP_EM']['reason'] = 'Conflicting latest source records'
        self.rows['FORWARDER']['scope'] = 'DC_ARRIVAL'
        self.assertIn('ambiguous', recommend(self.shipment, self.detail)['reasons'][0])
        self.rows['SAP_EM']['reason'] = ''
        self.rows['FORWARDER']['received'] = self.fmt(self.clock + timedelta(hours=1))
        self.assertIsNone(recommend(self.shipment, self.detail)['arrival'])

    def test_planned_only_no_scenario_clock(self):
        shipment = next(s for s in self.bundle['shipments'] if s['id'] == '0001001599')
        detail = {'referenceTime': '', 'milestones': [], 'sourceEtas': [{'source': 'ECC', 'value': '2026-12-25', 'scope': 'Shipment destination', 'zone': 'date only', 'timeKind': 'PLANNED'}]}
        result = recommend(shipment, detail)
        self.assertIsNone(result['arrival'])
        self.assertEqual(result['plannedReference']['zone'], 'date only')
        self.assertIn('replay time', result['reasons'][0])

    def test_actual_milestone_after_eta_rejects_both(self):
        self.detail['milestones'].append({'name': 'Progress', 'location': 'X', 'actual': self.fmt(self.clock - timedelta(hours=1)), 'zone': 'UTC'})
        for source in ('SAP_EM', 'FORWARDER'):
            self.rows[source]['value'] = self.fmt(self.clock - timedelta(hours=2))
        result = recommend(self.shipment, self.detail)
        self.assertIsNone(result['arrival'])
        self.assertTrue(any('milestone' in w for w in result['warnings']))


if __name__ == '__main__': unittest.main()
