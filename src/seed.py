"""Deterministic synthetic seed for Core Orders DB and Warehouse (WMS) state.

Generates 250 orders across a 48-hour operational window with 36 planted
integration defects across five failure modes:
  1. WEBHOOK_DROPPED       (11 orders): Core is PAID >4h, missing in WMS
  2. CALLBACK_MISSED       ( 8 orders): WMS is SHIPPED, Core still PROCESSING
  3. QUANTITY_DRIFT        ( 6 orders): WMS picked fewer units than Core billed
  4. DUPLICATE_FULFILLMENT ( 4 orders): Retry created two active WMS shipments
  5. CONTRACT_REJECTED     ( 7 orders): Core accepted bad phone/zip, WMS 422
"""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

REFERENCE_NOW = datetime(2026, 11, 10, 18, 0, 0, tzinfo=timezone.utc)

CITIES = [
    ("Bogota", "110111"),
    ("Medellin", "050021"),
    ("Cali", "760001"),
    ("Barranquilla", "080001"),
    ("Bucaramanga", "680001"),
]

SKUS = [
    ("SKU-KB-101", 185000),
    ("SKU-MS-204", 95000),
    ("SKU-MN-310", 720000),
    ("SKU-HD-402", 240000),
    ("SKU-DK-515", 310000),
]

WEBHOOK_DROPPED_IDS = {f"ORD-{1005 + i * 19}" for i in range(11)}
CALLBACK_MISSED_IDS = {f"ORD-{1012 + i * 27}" for i in range(8)}
QUANTITY_DRIFT_IDS = {f"ORD-{1018 + i * 33}" for i in range(6)}
DUPLICATE_FULFILLMENT_IDS = {"ORD-1031", "ORD-1089", "ORD-1160", "ORD-1215"}
CONTRACT_REJECTED_IDS = {
    "ORD-1022",
    "ORD-1056",
    "ORD-1094",
    "ORD-1133",
    "ORD-1171",
    "ORD-1208",
    "ORD-1241",
}


def build_dataset(seed: int = 42) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (core_orders, wms_fulfillments) as deterministic dicts."""
    rng = random.Random(seed)
    core_orders: list[dict[str, Any]] = []
    wms_fulfillments: list[dict[str, Any]] = []

    for idx in range(1, 251):
        order_id = f"ORD-{1000 + idx}"
        city, valid_zip = rng.choice(CITIES)
        sku, unit_price = rng.choice(SKUS)
        qty = rng.randint(2, 5) if order_id in QUANTITY_DRIFT_IDS else rng.randint(1, 4)
        age_hours = rng.uniform(5.0, 44.0)
        created_at = REFERENCE_NOW - timedelta(hours=age_hours)
        updated_at = created_at + timedelta(minutes=rng.randint(4, 35))

        phone = f"+57300{rng.randint(1000000, 9999999)}"
        postal_code = valid_zip

        if order_id in WEBHOOK_DROPPED_IDS:
            core_status = "PAID"
            core_orders.append(
                _make_order(
                    order_id, city, postal_code, phone, sku, qty, unit_price,
                    core_status, created_at, updated_at
                )
            )
            continue

        if order_id in CONTRACT_REJECTED_IDS:
            core_status = "PAID"
            if idx % 2 == 0:
                phone = ""
                error_code = "MISSING_PHONE"
            else:
                postal_code = "ABC-99"
                error_code = "INVALID_POSTAL_CODE"
            core_orders.append(
                _make_order(
                    order_id, city, postal_code, phone, sku, qty, unit_price,
                    core_status, created_at, updated_at
                )
            )
            wms_fulfillments.append(
                {
                    "fulfillment_id": f"WMS-{3000 + idx}",
                    "order_id": order_id,
                    "wms_status": "REJECTED_422",
                    "sku": sku,
                    "picked_qty": 0,
                    "tracking_code": None,
                    "error_code": error_code,
                    "synced_at": (updated_at + timedelta(minutes=1)).isoformat(),
                }
            )
            continue

        if order_id in CALLBACK_MISSED_IDS:
            core_status = "PROCESSING"
            wms_status = "SHIPPED"
            tracking = f"CO-TRK-{90000 + idx}"
            core_orders.append(
                _make_order(
                    order_id, city, postal_code, phone, sku, qty, unit_price,
                    core_status, created_at, updated_at
                )
            )
            wms_fulfillments.append(
                {
                    "fulfillment_id": f"WMS-{3000 + idx}",
                    "order_id": order_id,
                    "wms_status": wms_status,
                    "sku": sku,
                    "picked_qty": qty,
                    "tracking_code": tracking,
                    "error_code": None,
                    "synced_at": (updated_at + timedelta(hours=2)).isoformat(),
                }
            )
            continue

        if order_id in QUANTITY_DRIFT_IDS:
            core_status = "SHIPPED"
            wms_status = "SHIPPED"
            tracking = f"CO-TRK-{90000 + idx}"
            core_orders.append(
                _make_order(
                    order_id, city, postal_code, phone, sku, qty, unit_price,
                    core_status, created_at, updated_at
                )
            )
            wms_fulfillments.append(
                {
                    "fulfillment_id": f"WMS-{3000 + idx}",
                    "order_id": order_id,
                    "wms_status": wms_status,
                    "sku": sku,
                    "picked_qty": qty - 1,
                    "tracking_code": tracking,
                    "error_code": None,
                    "synced_at": (updated_at + timedelta(hours=1)).isoformat(),
                }
            )
            continue

        if order_id in DUPLICATE_FULFILLMENT_IDS:
            core_status = "SHIPPED"
            core_orders.append(
                _make_order(
                    order_id, city, postal_code, phone, sku, qty, unit_price,
                    core_status, created_at, updated_at
                )
            )
            wms_fulfillments.append(
                {
                    "fulfillment_id": f"WMS-{3000 + idx}-A",
                    "order_id": order_id,
                    "wms_status": "SHIPPED",
                    "sku": sku,
                    "picked_qty": qty,
                    "tracking_code": f"CO-TRK-{90000 + idx}A",
                    "error_code": None,
                    "synced_at": (updated_at + timedelta(minutes=15)).isoformat(),
                }
            )
            wms_fulfillments.append(
                {
                    "fulfillment_id": f"WMS-{3000 + idx}-B",
                    "order_id": order_id,
                    "wms_status": "SHIPPED",
                    "sku": sku,
                    "picked_qty": qty,
                    "tracking_code": f"CO-TRK-{90000 + idx}B",
                    "error_code": None,
                    "synced_at": (updated_at + timedelta(minutes=17)).isoformat(),
                }
            )
            continue

        # Healthy aligned order
        status_pair = rng.choice(
            [
                ("PROCESSING", "PACKING", None),
                ("SHIPPED", "SHIPPED", f"CO-TRK-{90000 + idx}"),
                ("DELIVERED", "DELIVERED", f"CO-TRK-{90000 + idx}"),
                ("CANCELLED", "CANCELLED", None),
            ]
        )
        core_status, wms_status, tracking = status_pair
        picked_qty = 0 if wms_status == "CANCELLED" else qty
        core_orders.append(
            _make_order(
                order_id, city, postal_code, phone, sku, qty, unit_price,
                core_status, created_at, updated_at
            )
        )
        wms_fulfillments.append(
            {
                "fulfillment_id": f"WMS-{3000 + idx}",
                "order_id": order_id,
                "wms_status": wms_status,
                "sku": sku,
                "picked_qty": picked_qty,
                "tracking_code": tracking,
                "error_code": None,
                "synced_at": (updated_at + timedelta(minutes=20)).isoformat(),
            }
        )

    return core_orders, wms_fulfillments


def _make_order(
    order_id: str,
    city: str,
    postal_code: str,
    phone: str,
    sku: str,
    qty: int,
    unit_price: int,
    status: str,
    created_at: datetime,
    updated_at: datetime,
) -> dict[str, Any]:
    return {
        "order_id": order_id,
        "customer_city": city,
        "postal_code": postal_code,
        "recipient_phone": phone,
        "sku": sku,
        "ordered_qty": qty,
        "unit_price_cop": unit_price,
        "order_total_cop": qty * unit_price,
        "core_status": status,
        "created_at": created_at.isoformat(),
        "updated_at": updated_at.isoformat(),
    }


def load_into_sqlite(conn: sqlite3.Connection | None = None) -> sqlite3.Connection:
    """Create tables and load both Core and WMS snapshots into SQLite."""
    if conn is None:
        conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row

    core_orders, wms_fulfillments = build_dataset()
    cur = conn.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS core_orders;
        DROP TABLE IF EXISTS wms_fulfillments;

        CREATE TABLE core_orders (
            order_id TEXT PRIMARY KEY,
            customer_city TEXT NOT NULL,
            postal_code TEXT NOT NULL,
            recipient_phone TEXT NOT NULL,
            sku TEXT NOT NULL,
            ordered_qty INTEGER NOT NULL,
            unit_price_cop INTEGER NOT NULL,
            order_total_cop INTEGER NOT NULL,
            core_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE wms_fulfillments (
            fulfillment_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            wms_status TEXT NOT NULL,
            sku TEXT NOT NULL,
            picked_qty INTEGER NOT NULL,
            tracking_code TEXT,
            error_code TEXT,
            synced_at TEXT NOT NULL
        );

        CREATE INDEX idx_wms_order_id ON wms_fulfillments(order_id);
        """
    )

    cur.executemany(
        """
        INSERT INTO core_orders (
            order_id, customer_city, postal_code, recipient_phone,
            sku, ordered_qty, unit_price_cop, order_total_cop,
            core_status, created_at, updated_at
        ) VALUES (
            :order_id, :customer_city, :postal_code, :recipient_phone,
            :sku, :ordered_qty, :unit_price_cop, :order_total_cop,
            :core_status, :created_at, :updated_at
        )
        """,
        core_orders,
    )

    cur.executemany(
        """
        INSERT INTO wms_fulfillments (
            fulfillment_id, order_id, wms_status, sku,
            picked_qty, tracking_code, error_code, synced_at
        ) VALUES (
            :fulfillment_id, :order_id, :wms_status, :sku,
            :picked_qty, :tracking_code, :error_code, :synced_at
        )
        """,
        wms_fulfillments,
    )
    conn.commit()
    return conn
