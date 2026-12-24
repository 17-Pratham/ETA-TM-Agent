import json
from unittest.mock import patch
import unittest
import io
from pathlib import Path
import openpyxl
from convert_shipments import build, sheet_rows
from convert_investigations import create_details
from generate_active import generate, DEFAULT_INPUT


class ActiveWorkbookTests(unittest.TestCase):
    def setUp(self):
        self.w = openpyxl.load_workbook(DEFAULT_INPUT, data_only=True)

    def tearDown(self):
        self.w.close()

    def make_legacy_fixture(self):
        identifier = '0001001599'
        for name in ('Scenario_Clock', 'ETA_Snapshots'):
            sheet = self.w[name]
            headers = [cell.value for cell in sheet[1]]
            column = headers.index('shipment_no') + 1
            for index in range(sheet.max_row, 1, -1):
                if sheet.cell(index, column).value == identifier:
                    sheet.delete_rows(index)
        sheet = self.w['Legacy_Normalization']
        headers = [cell.value for cell in sheet[1]]
        sheet.cell(2, headers.index('snapshot') + 1).value = '2026-12-26 16:00 local'

    def test_new_workbook_links_and_missing_data(self):
        self.make_legacy_fixture()
        shipments = build(self.w)
        details = create_details(self.w)
        self.assertEqual(len(shipments), 10)
        self.assertEqual(len({s['id'] for s in shipments}), 10)
        self.assertTrue(all(s['id'].startswith('0') for s in shipments))
        self.assertEqual(set(details), {s['id'] for s in shipments})
        for s in shipments:
            d = details[s['id']]
            if s['id'] == '0001001599':
                self.assertEqual(d['legs'], [])
                self.assertFalse(s['latestEta'])
                self.assertTrue(d['milestones'])
                self.assertTrue(d['evidence'])
                self.assertTrue(all(m['zone'] == 'destination local' for m in d['milestones']))
            else:
                self.assertEqual(len(d['legs']), 3)
                self.assertTrue(s['latestEta'])
                self.assertTrue(d['milestones'])

    def test_source_snapshots_and_legacy_fallback(self):
        self.make_legacy_fixture()
        details = create_details(self.w)
        for identifier, detail in details.items():
            rows = {r['source']: r for r in detail['sourceEtas']}
            self.assertEqual(set(rows), {'ECC', 'SAP_EM', 'FORWARDER', 'JDA_DERIVED'})
            if identifier == '0001001599':
                self.assertEqual(rows['ECC']['zone'], 'date only')
                self.assertEqual(rows['ECC']['received'], '')
                self.assertTrue(all(not rows[k]['value'] for k in ('SAP_EM', 'FORWARDER', 'JDA_DERIVED')))
            else:
                self.assertTrue(all(rows[k]['value'] and rows[k]['scenarioId'] for k in rows))
                self.assertTrue(all(rows[k]['zone'] == 'UTC' and rows[k]['scope'] == 'DC_ARRIVAL' for k in rows))
                self.assertTrue(rows['JDA_DERIVED']['derived'])
                self.assertEqual(rows['JDA_DERIVED']['timeKind'], 'DERIVED_PLANNING_DATE')
                self.assertTrue(all(identifier in rows[k]['reference'] for k in ('ECC', 'SAP_EM', 'FORWARDER')))

    def test_source_selection_conflict_future_scope_and_staleness(self):
        from datetime import datetime, timedelta
        sheet = self.w['ETA_Snapshots']
        headers = [c.value for c in sheet[1]]
        col = {name: headers.index(name) + 1 for name in headers}
        original = [cell.value for cell in sheet[2]]
        identifier = original[col['shipment_no'] - 1]
        # A tied, conflicting value for the same source must be unavailable.
        conflict = original.copy()
        conflict[col['eta_utc'] - 1] += timedelta(days=1)
        sheet.append(conflict)
        rows = {r['source']: r for r in create_details(self.w)[identifier]['sourceEtas']}
        self.assertEqual(rows['ECC']['value'], '')
        self.assertEqual(rows['ECC']['reason'], 'Conflicting latest source records')
        sheet.delete_rows(sheet.max_row)
        # A later report beyond the replay clock must not replace the eligible one.
        future = original.copy()
        clock = self.w['Scenario_Clock'].cell(2, 3).value
        future[col['received_utc'] - 1] = clock + timedelta(days=1)
        future[col['eta_utc'] - 1] += timedelta(days=10)
        sheet.append(future)
        rows = {r['source']: r for r in create_details(self.w)[identifier]['sourceEtas']}
        self.assertEqual(rows['ECC']['value'], original[col['eta_utc'] - 1].isoformat() + 'Z')
        # Scope labels are preserved, and the existing 48-hour rule applies to source estimates.
        sheet.cell(3, col['eta_scope']).value = 'PORT_ARRIVAL'
        sheet.cell(3, col['received_utc']).value = clock - timedelta(days=3)
        rows = {r['source']: r for r in create_details(self.w)[identifier]['sourceEtas']}
        self.assertEqual(rows['SAP_EM']['scope'], 'PORT_ARRIVAL')
        self.assertTrue(rows['SAP_EM']['stale'])
        self.assertIsNone(rows['ECC']['stale'])

    def test_unmatched_scenario_records_are_not_linked(self):
        original = create_details(self.w)
        sheet = self.w['Shipment_Legs']
        headers = [c.value for c in sheet[1]]
        id_col = headers.index('shipment_no') + 1
        scenario_col = headers.index('scenario_id') + 1
        shipment = sheet.cell(2, id_col).value
        sheet.cell(2, scenario_col).value = 'UNMATCHED_SCENARIO'
        details = create_details(self.w)
        self.assertEqual(len(details[shipment]['legs']), len(original[shipment]['legs']) - 1)
        self.assertEqual(sum(len(d['legs']) for d in details.values()), sum(len(d['legs']) for d in original.values()) - 1)

    def test_completed_shipments_are_excluded(self):
        sheet = self.w['Shipments']
        headers = [c.value for c in sheet[1]]
        col = headers.index('ecc_shipment_status') + 1
        sheet.cell(2, col).value = '7 - Shipment completed'
        self.assertEqual(len(build(self.w)), 9)
        self.assertEqual(len(create_details(self.w)), 9)

    def test_legacy_selector_is_read_from_metadata(self):
        self.make_legacy_fixture()
        old, new = '0001001599', '0009001599'
        for name in ('Shipments', 'EM_Milestones', 'Forwarder_EDI_Status'):
            sheet = self.w[name]
            headers = [c.value for c in sheet[1]]
            col = headers.index('shipment_no') + 1
            for row in list(sheet.iter_rows(min_row=2)):
                if row[col - 1].value == old:
                    row[col - 1].value = new
        sheet = self.w['Legacy_Normalization']
        sheet.cell(2, 2).value = 'shipment_no begins 000900'
        d = create_details(self.w)[new]
        self.assertTrue(d['milestones'])
        self.assertTrue(d['evidence'])

    def test_headers_and_errors(self):
        self.w['Shipments'].insert_rows(1)
        self.w['Shipments'].cell(1, 1).value = 'notice'
        self.assertEqual(len(build(self.w)), 10)
        self.w['Shipments'].cell(2, 1).value = 'wrong'
        with self.assertRaisesRegex(ValueError, 'shipment_no'):
            build(self.w)
        del self.w['Scenario_Clock']
        with self.assertRaisesRegex(ValueError, 'Scenario_Clock'):
            build(self.w)

    def test_failed_generation_preserves_bundle(self):
        del self.w['ETA_Snapshots']
        with patch('generate_active.openpyxl.load_workbook', return_value=self.w), patch('generate_active.os.replace') as replace:
            with self.assertRaises(ValueError):
                generate(DEFAULT_INPUT, Path('unused.json'))
            replace.assert_not_called()
        data = json.loads((Path(__file__).resolve().parents[1] / 'src/features/shipments/data/active-shipments.json').read_text(encoding='utf8'))
        self.assertEqual((len(data['shipments']), len(data['investigations'])), (10, 10))

    def test_checkpoint_survives_regeneration_and_location_change(self):
        sheet = self.w['Milestone_Expectations']
        sheet.cell(1, sheet.max_column + 1).value = 'leg_sequence'
        headers = [cell.value for cell in sheet[1]]
        sample = [cell.value for cell in sheet[2]]
        sample[headers.index('event_code')] = 'ROAD_CHECKPOINT'
        sample[headers.index('leg_sequence')] = 3
        sheet.append(sample)
        identifier = sample[headers.index('shipment_no')]
        captured = []
        class MemoryFile(io.StringIO):
            name = 'checkpoint-test-nonexistent.tmp'
            def fileno(self): return 1
            def __exit__(self, *args): captured.append(self.getvalue()); return super().__exit__(*args)
        with patch('generate_active.openpyxl.load_workbook', return_value=self.w), patch.object(self.w, 'close'), patch('generate_active.tempfile.NamedTemporaryFile', side_effect=lambda **kwargs: MemoryFile()), patch('generate_active.os.fsync'), patch('generate_active.os.replace'):
            generate(DEFAULT_INPUT, Path('checkpoint-test-output.json'))
            first = next(event for event in json.loads(captured[-1])['investigations'][identifier]['milestones'] if event.get('checkpointType') == 'ROAD_CHECKPOINT')
            self.assertEqual(first['legSequence'], 3)
            self.assertEqual(first['checkpointType'], 'ROAD_CHECKPOINT')
            sheet.cell(sheet.max_row, headers.index('location_id') + 1).value = 'USRENO'
            generate(DEFAULT_INPUT, Path('checkpoint-test-output.json'))
            second = next(event for event in json.loads(captured[-1])['investigations'][identifier]['milestones'] if event.get('checkpointType') == 'ROAD_CHECKPOINT')
            self.assertNotEqual(first['checkpointLocation'], second['checkpointLocation'])



if __name__ == '__main__': unittest.main()

