import copy
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.history import historical_evidence


class HistoricalEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.record = {'shipment': {'id': 'active', 'origin': 'Origin', 'destination': 'DC', 'mode': 'ROAD', 'carrier': 'Carrier A'}, 'investigation': {'referenceTime': '2026-06-30T12:00:00Z'}}
        self.shipments, self.arrivals = [], []
        for i in range(5):
            identifier = f'000100{i:04d}'
            self.shipments.append({'shipment_no': identifier, 'inbound_delivery_no': f'D{i}', 'dest_plant': 'P', 'origin_location': 'Origin', 'dest_plant_name': 'DC', 'mode': 'ROAD', 'forwarding_agent_name': 'Carrier A' if i < 3 else 'Carrier B', 'ship_date': '2026-06-01', 'ecc_planned_arrival_date': '2026-06-03', 'ecc_shipment_status': '7 - Shipment completed'})
            self.arrivals.append({'shipment_no': identifier, 'inbound_delivery_no': f'D{i}', 'dest_plant': 'P', 'actual_dock_arrival_ts': f'2026-06-0{3 + i} 12:00:00', 'gr_posting_date': f'2026-06-0{3 + i}', 'gr_status': 'POSTED'})

    def calculate(self):
        with patch('backend.app.history._load', return_value=(self.shipments, self.arrivals)):
            return historical_evidence(self.record)

    def test_route_mode_carrier_threshold_and_calendar_metrics(self):
        result = self.calculate()
        self.assertEqual(result['sampleSize'], 5)
        self.assertIsNone(result['matching']['carrier'])
        self.assertEqual(result['metrics'], {'medianTransitCalendarDays': 4, 'lateCount': 4, 'latePercent': 80.0, 'medianLateCalendarDays': 2.5})
        for row in self.shipments: row['forwarding_agent_name'] = 'Carrier A'
        other = copy.deepcopy(self.shipments[0]); other['shipment_no'] = '0001009999'; other['inbound_delivery_no'] = 'other'; other['forwarding_agent_name'] = 'Carrier B'
        self.shipments.append(other)
        self.arrivals.append({**self.arrivals[0], 'shipment_no': '0001009999', 'inbound_delivery_no': 'other'})
        result = self.calculate()
        self.assertEqual(result['matching']['carrier'], 'Carrier A')
        self.assertEqual(result['excluded']['different carrier'], 1)
        self.assertEqual(result['sampleSize'], 5)
        self.shipments[1]['origin_location'] = 'Unrelated'
        self.shipments[2]['mode'] = 'OCEAN'
        self.assertEqual(self.calculate()['sampleSize'], 4)

    def test_cutoff_posting_duplicates_and_invalid_dates(self):
        self.record['investigation']['referenceTime'] = '2026-06-08T00:00:00Z'
        self.arrivals[0]['gr_posting_date'] = '2026-06-08'
        self.arrivals[1]['actual_dock_arrival_ts'] = 'bad-date'
        self.arrivals.append(copy.deepcopy(self.arrivals[2]))
        self.shipments[3]['inbound_delivery_no'] = 'wrong'
        result = self.calculate()
        self.assertEqual(result['status'], 'insufficient comparable history')
        self.assertEqual(result['sampleSize'], 0)
        self.assertEqual(result['excluded']['ambiguous or missing join'], 2)
        self.assertEqual(result['excluded']['invalid or incomplete dates'], 1)
        self.assertEqual(result['excluded']['outcome not yet available by cutoff'], 2)
        self.assertIsNone(result['metrics'])

    def test_missing_cutoff_route_and_workbook(self):
        self.record['investigation']['referenceTime'] = ''
        self.assertIn('cutoff', self.calculate()['reason'])
        self.record['investigation']['referenceTime'] = '2026-06-30T12:00:00Z'
        self.record['shipment']['origin'] = ''
        self.assertIn('missing', self.calculate()['reason'])
        self.record['shipment']['origin'] = 'Origin'
        result = historical_evidence(self.record, Path('no-such-history.xlsx'))
        self.assertIn('unavailable', result['reason'])

    def test_timezone_aware_source_and_noncompleted_are_excluded(self):
        self.arrivals[0]['actual_dock_arrival_ts'] = '2026-06-03T12:00:00+01:00'
        self.shipments[1]['ecc_shipment_status'] = 'In transit'
        self.assertEqual(self.calculate()['sampleSize'], 3)
        self.assertEqual(self.calculate()['excluded']['invalid or incomplete dates'], 1)
        self.assertEqual(self.calculate()['excluded']['not completed or not posted'], 1)


if __name__ == '__main__': unittest.main()
