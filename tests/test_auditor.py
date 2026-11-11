"""Automated test suite for Order Sync Auditor and Mock WMS API."""

from __future__ import annotations

import unittest

from src.auditor import run_reconciliation, summarize_counts
from src.mock_wms_api import WMSApp, validate_dispatch_payload
from src.seed import build_dataset, load_into_sqlite


class OrderSyncAuditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conn = load_into_sqlite()
        cls.discrepancies = run_reconciliation(cls.conn)
        cls.summary = summarize_counts(cls.discrepancies)
        cls.app = WMSApp()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def test_seed_builds_250_core_orders(self) -> None:
        orders, _ = build_dataset()
        self.assertEqual(len(orders), 250)

    def test_total_discrepancy_count_is_36(self) -> None:
        self.assertEqual(len(self.discrepancies), 36)

    def test_defect_breakdown_matches_planted_counts(self) -> None:
        self.assertEqual(self.summary["WEBHOOK_DROPPED"]["count"], 11)
        self.assertEqual(self.summary["CALLBACK_MISSED"]["count"], 8)
        self.assertEqual(self.summary["QUANTITY_DRIFT"]["count"], 6)
        self.assertEqual(self.summary["DUPLICATE_FULFILLMENT"]["count"], 4)
        self.assertEqual(self.summary["CONTRACT_REJECTED"]["count"], 7)

    def test_p1_severity_assigned_to_duplicates_and_dropped_webhooks(self) -> None:
        self.assertEqual(self.summary["DUPLICATE_FULFILLMENT"]["severity"], "P1")
        self.assertEqual(self.summary["WEBHOOK_DROPPED"]["severity"], "P1")

    def test_wms_health_endpoint_returns_200(self) -> None:
        code, body = self.app.handle_get("/v1/health")
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "ok")

    def test_dropped_webhook_order_returns_404_in_wms(self) -> None:
        code, body = self.app.handle_get("/v1/fulfillments/ORD-1005")
        self.assertEqual(code, 404)
        self.assertEqual(body["error"], "NOT_FOUND")

    def test_duplicate_fulfillment_order_returns_two_tracking_codes(self) -> None:
        code, body = self.app.handle_get("/v1/fulfillments/ORD-1031")
        self.assertEqual(code, 200)
        self.assertEqual(body["count"], 2)

    def test_contract_validator_accepts_valid_payload(self) -> None:
        code, body = validate_dispatch_payload(
            {
                "order_id": "ORD-1500",
                "recipient_phone": "+573001234567",
                "postal_code": "110111",
                "ordered_qty": 2,
            }
        )
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "ACCEPTED")

    def test_contract_validator_rejects_missing_phone_and_bad_zip(self) -> None:
        code, body = validate_dispatch_payload(
            {
                "order_id": "ORD-1022",
                "recipient_phone": "",
                "postal_code": "ABC-99",
                "ordered_qty": 1,
            }
        )
        self.assertEqual(code, 422)
        error_codes = {e["code"] for e in body["errors"]}
        self.assertIn("MISSING_PHONE", error_codes)
        self.assertIn("INVALID_POSTAL_CODE", error_codes)


if __name__ == "__main__":
    unittest.main()
