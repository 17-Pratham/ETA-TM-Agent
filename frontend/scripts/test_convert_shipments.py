import unittest
from datetime import datetime
from convert_shipments import build


class Sheet:
    def __init__(self, rows): self.rows = rows
    def iter_rows(self, values_only): return iter(self.rows)


def workbook(eta='2026-12-21T00:00:00Z', received='2026-12-14T05:00:00Z', scope='DC_ARRIVAL', extra=()):
    shipment = [('notice',), ('shipment_no', 'origin_location', 'dest_plant_name', 'mode', 'forwarding_agent_name', 'ecc_planned_arrival_date', 'ecc_shipment_status'), ('0002000001', 'A', 'B', 'OCEAN', 'Carrier', datetime(2026, 12, 15), '5 - Shipment start (in transit)')]
    columns = ('scenario_id', 'shipment_no', 'source', 'eta_scope', 'time_kind', 'eta_utc', 'received_utc')
    snapshots = [columns, ('SC01', '0002000001', 'ECC', 'DC_ARRIVAL', 'PLANNED', '2026-12-15T00:00:00Z', '2026-12-01T00:00:00Z'), ('SC01', '0002000001', 'FORWARDER', scope, 'ESTIMATED', eta, received), *extra]
    clocks = [('scenario_id', 'shipment_no', 'as_of_utc'), ('SC01', '0002000001', '2026-12-14T06:00:00Z')]
    return {'Shipments': Sheet(shipment), 'ETA_Snapshots': Sheet(snapshots), 'Scenario_Clock': Sheet(clocks)}


class ClassificationTests(unittest.TestCase):
    def classify(self, **kwargs): return build(workbook(**kwargs))[0]
    def test_delayed_and_on_track(self):
        self.assertEqual(self.classify()['arrivalStatus'], 'Delayed')
        self.assertEqual(self.classify(eta='2026-12-15T00:00:00Z')['arrivalStatus'], 'On track')
    def test_stale_scope_and_future_are_not_assessed(self):
        self.assertEqual(self.classify(received='2026-12-11T00:00:00Z')['arrivalStatus'], 'Not assessed')
        self.assertEqual(self.classify(scope='PORT_ARRIVAL')['arrivalStatus'], 'Not assessed')
        self.assertEqual(self.classify(received='2026-12-15T00:00:00Z')['arrivalStatus'], 'Not assessed')
    def test_conflicting_tied_reports_are_not_assessed(self):
        extra = [('SC01', '0002000001', 'SAP_EM', 'DC_ARRIVAL', 'ESTIMATED', '2026-12-16T00:00:00Z', '2026-12-14T05:00:00Z')]
        self.assertEqual(self.classify(extra=extra)['arrivalStatus'], 'Not assessed')
    def test_bad_timestamp_is_not_assessed(self):
        self.assertEqual(self.classify(eta='not-a-date')['arrivalStatus'], 'Not assessed')


if __name__ == '__main__': unittest.main()
