# Order Sync Auditor

Out of 250 orders across a 48-hour window, 36 drifted out of sync between the Core order database and the Warehouse Management System (WMS), exposing $15,845,000 COP in unshipped paid orders, double-shipped retries, and unadjusted short-picks.

Most support queues discover integration drift the slow way: a customer writes in four days later asking why their paid order never moved, or finance spots two tracking numbers billed against a single checkout. This tool catches all five failure modes before they hit the ticket queue. It loads a deterministic 250-order snapshot into SQLite, serves the warehouse side over a local REST API, runs SQL reconciliation checks across both sides, and ranks every mismatch by severity and COP exposure.

![Terminal audit summary showing all five failure modes and their COP exposure](assets/audit-summary.png)

## Audit findings on the 250-order snapshot

| Severity | Failure Mode | Orders | COP Exposure | What went wrong |
|---|---|---:|---:|---|
| P1 | `DUPLICATE_FULFILLMENT` | 4 | $2,095,000 | Timeout retry created two active warehouse shipments with distinct tracking codes |
| P1 | `WEBHOOK_DROPPED` | 11 | $5,370,000 | Order sits in `PAID` in Core for over 4 hours while `GET /v1/fulfillments/<id>` returns `404` |
| P2 | `CONTRACT_REJECTED` | 7 | $5,630,000 | Core accepted an empty phone or malformed postal code; WMS rejected the dispatch with HTTP `422` |
| P2 | `QUANTITY_DRIFT` | 6 | $2,750,000 | Packing station short-picked the line item (`picked_qty < ordered_qty`) without adjusting Core |
| P3 | `CALLBACK_MISSED` | 8 | $0 | Parcel shipped with a valid carrier tracking code, but Core is still stuck on `PROCESSING` |
| **Total** | **All discrepancies** | **36** | **$15,845,000** | **214 of 250 orders (85.6%) reconciled cleanly** |

Full per-order output lives in [`reports/latest_audit.md`](reports/latest_audit.md) and [`reports/discrepancies.csv`](reports/discrepancies.csv).

## Run it

Pure Python 3 standard library (`sqlite3`, `http.server`, `unittest`, `csv`). No packages to install.

```bash
# 1. Run the SQL + API reconciliation audit and regenerate reports/
python -m src.auditor

# 2. Run the 9 automated unit and contract tests
python -m unittest discover -s tests -v

# 3. Start the local Mock WMS REST API on http://127.0.0.1:8089
python -m src.mock_wms_api --port 8089
```

With the mock server running, you can reproduce individual failure modes directly from curl or import [`postman/order-sync-auditor.postman_collection.json`](postman/order-sync-auditor.postman_collection.json) into Postman:

```bash
# Dropped webhook: Core says PAID, WMS returns 404 Not Found
curl http://127.0.0.1:8089/v1/fulfillments/ORD-1005

# Duplicate shipment on retry: returns 2 active fulfillments (CO-TRK-90031A and CO-TRK-90031B)
curl http://127.0.0.1:8089/v1/fulfillments/ORD-1031

# Contract validation: returns HTTP 422 with field-level error codes
curl -X POST http://127.0.0.1:8089/v1/fulfillments/validate \
  -H "Content-Type: application/json" \
  -d '{"order_id":"ORD-1022","postal_code":"ABC-99","recipient_phone":"","ordered_qty":1}'
```

## How the reconciliation query isolates each bug

All five checks run in a single pass in [`src/auditor.py`](src/auditor.py) (and as standalone queries in [`sql/reconciliation_checks.sql`](sql/reconciliation_checks.sql)):

1. First, a CTE aggregates `wms_fulfillments` by `order_id` to count active fulfillment rows, sum `picked_qty`, and concatenate tracking codes. Aggregating before joining prevents duplicate rows from inflating line-item totals.
2. A `LEFT JOIN` from `core_orders` to that CTE surfaces dropped webhooks immediately (`w.order_id IS NULL AND c.core_status = 'PAID'`).
3. A `CASE` classifier orders rules by blast radius: duplicate shipments and dropped webhooks page on-call as `P1`, 422 contract rejections and short-picks queue for ops adjustment as `P2`, and missed shipment callbacks queue for webhook replay as `P3`.

## Where this came from

During my support analyst internship, a big share of L2 escalations boiled down to state drift between our core order platform and the warehouse system. All 250 orders in [`src/seed.py`](src/seed.py) are synthetic and generated deterministically (`seed=42`) so the failure modes can be reproduced and tested safely.

## Repository layout

```text
order-sync-auditor/
├── src/
│   ├── seed.py           # Deterministic 250-order generator + SQLite loader
│   ├── mock_wms_api.py   # Local REST API + HTTP 422 payload contract validator
│   └── auditor.py        # SQL reconciliation engine and report writer
├── sql/
│   └── reconciliation_checks.sql
├── postman/
│   └── order-sync-auditor.postman_collection.json
├── reports/
│   ├── latest_audit.md
│   └── discrepancies.csv
└── tests/
    └── test_auditor.py
```

## License

MIT. See [LICENSE](LICENSE).
