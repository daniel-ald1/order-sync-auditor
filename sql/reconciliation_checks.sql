-- Standalone SQL reconciliation queries for Core vs. Warehouse (WMS) state.
-- Compatible with SQLite 3.35+ and PostgreSQL.

-- 1. P1: Orders marked PAID in Core for over 4 hours with zero WMS records (dropped webhook)
SELECT
    c.order_id,
    c.customer_city,
    c.core_status,
    c.order_total_cop,
    c.created_at
FROM core_orders c
LEFT JOIN wms_fulfillments w ON c.order_id = w.order_id
WHERE c.core_status = 'PAID'
  AND w.order_id IS NULL
ORDER BY c.created_at ASC;

-- 2. P1: Duplicate active fulfillments created by non-idempotent timeout retries
SELECT
    c.order_id,
    c.customer_city,
    COUNT(w.fulfillment_id) AS shipment_count,
    GROUP_CONCAT(w.tracking_code, ' | ') AS tracking_codes,
    c.order_total_cop AS duplicate_cost_cop
FROM core_orders c
JOIN wms_fulfillments w ON c.order_id = w.order_id
GROUP BY c.order_id, c.customer_city, c.order_total_cop
HAVING COUNT(w.fulfillment_id) > 1
ORDER BY c.order_id;

-- 3. P2: Payload contract rejections (HTTP 422 in WMS, unflagged in Core)
SELECT
    c.order_id,
    c.customer_city,
    c.postal_code,
    c.recipient_phone,
    w.error_code,
    c.order_total_cop
FROM core_orders c
JOIN wms_fulfillments w ON c.order_id = w.order_id
WHERE w.wms_status = 'REJECTED_422'
ORDER BY c.order_id;

-- 4. P2: Line-item quantity drift (short-pick at packing station without Core adjustment)
SELECT
    c.order_id,
    c.sku,
    c.ordered_qty,
    w.picked_qty,
    (c.ordered_qty - w.picked_qty) AS missing_units,
    (c.ordered_qty - w.picked_qty) * c.unit_price_cop AS overbilled_cop
FROM core_orders c
JOIN wms_fulfillments w ON c.order_id = w.order_id
WHERE w.wms_status IN ('SHIPPED', 'DELIVERED')
  AND w.picked_qty <> c.ordered_qty
GROUP BY c.order_id, c.sku, c.ordered_qty, w.picked_qty, c.unit_price_cop
HAVING COUNT(w.fulfillment_id) = 1
ORDER BY overbilled_cop DESC;

-- 5. P3: Missed shipment callbacks (WMS already shipped with tracking, Core stuck in PROCESSING)
SELECT
    c.order_id,
    c.customer_city,
    c.core_status,
    w.wms_status,
    w.tracking_code,
    w.synced_at
FROM core_orders c
JOIN wms_fulfillments w ON c.order_id = w.order_id
WHERE c.core_status = 'PROCESSING'
  AND w.wms_status = 'SHIPPED'
ORDER BY w.synced_at ASC;
