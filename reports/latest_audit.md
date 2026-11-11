# Order Sync Audit Report

Snapshot comparison of 250 Core orders against Warehouse (WMS) fulfillment state.

- Total orders audited: 250
- Healthy aligned orders: 214 (85.6%)
- Discrepancies isolated: 36 (14.4%)
- Total value exposed: $15,845,000 COP

## Breakdown by failure mode

| Severity | Defect Type | Orders | Exposure (COP) | Root Cause |
|---|---|---:|---:|---|
| P1 | `DUPLICATE_FULFILLMENT` | 4 | $2,095,000 | Timeout retry dispatched a second parcel without idempotency key check |
| P1 | `WEBHOOK_DROPPED` | 11 | $5,370,000 | Order paid in Core but outbound dispatch event never reached WMS |
| P2 | `CONTRACT_REJECTED` | 7 | $5,630,000 | WMS rejected payload with HTTP 422 (missing phone or invalid 6-digit postal code) |
| P2 | `QUANTITY_DRIFT` | 6 | $2,750,000 | Short-pick at packing station never triggered partial-refund adjustment in Core |
| P3 | `CALLBACK_MISSED` | 8 | $0 | Parcel left warehouse with tracking number, inbound status webhook failed |

## Sample P1 tickets (first 10)

| Order ID | Severity | Defect | City | Core | WMS | Exposure (COP) | Evidence |
|---|---|---|---|---|---|---:|---|
| `ORD-1031` | P1 | `DUPLICATE_FULFILLMENT` | Bucaramanga | SHIPPED | SHIPPED | $185,000 | 2 active shipments billed once (CO-TRK-90031A | CO-TRK-90031B) |
| `ORD-1089` | P1 | `DUPLICATE_FULFILLMENT` | Barranquilla | SHIPPED | SHIPPED | $285,000 | 2 active shipments billed once (CO-TRK-90089A | CO-TRK-90089B) |
| `ORD-1160` | P1 | `DUPLICATE_FULFILLMENT` | Bogota | SHIPPED | SHIPPED | $1,440,000 | 2 active shipments billed once (CO-TRK-90160A | CO-TRK-90160B) |
| `ORD-1215` | P1 | `DUPLICATE_FULFILLMENT` | Bucaramanga | SHIPPED | SHIPPED | $185,000 | 2 active shipments billed once (CO-TRK-90215A | CO-TRK-90215B) |
| `ORD-1005` | P1 | `WEBHOOK_DROPPED` | Barranquilla | PAID | MISSING | $555,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
| `ORD-1024` | P1 | `WEBHOOK_DROPPED` | Medellin | PAID | MISSING | $555,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
| `ORD-1043` | P1 | `WEBHOOK_DROPPED` | Bucaramanga | PAID | MISSING | $720,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
| `ORD-1062` | P1 | `WEBHOOK_DROPPED` | Barranquilla | PAID | MISSING | $310,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
| `ORD-1081` | P1 | `WEBHOOK_DROPPED` | Cali | PAID | MISSING | $740,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
| `ORD-1100` | P1 | `WEBHOOK_DROPPED` | Bucaramanga | PAID | MISSING | $285,000 | Core PAID >4h ago; GET /v1/fulfillments/<id> returns 404 |
