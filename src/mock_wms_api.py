"""Local HTTP mock of the Warehouse Management System (WMS) REST API.

Endpoints:
  GET  /v1/health                  -> {"status": "ok", "total_records": 243}
  GET  /v1/fulfillments            -> list all WMS fulfillment records
  GET  /v1/fulfillments/<order_id> -> 200 list of records for order_id, or 404
  POST /v1/fulfillments/validate   -> validate outbound dispatch payload (200 or 422)

Run standalone:
  py -3 -m src.mock_wms_api --port 8089
"""

from __future__ import annotations

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from src.seed import build_dataset

POSTAL_RE = re.compile(r"^\d{6}$")
PHONE_RE = re.compile(r"^\+573\d{9}$")


def validate_dispatch_payload(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Validate an order dispatch payload against WMS contract rules."""
    errors: list[dict[str, str]] = []

    order_id = str(payload.get("order_id", "")).strip()
    if not order_id.startswith("ORD-"):
        errors.append({"field": "order_id", "code": "INVALID_ORDER_ID"})

    phone = str(payload.get("recipient_phone", "")).strip()
    if not phone:
        errors.append({"field": "recipient_phone", "code": "MISSING_PHONE"})
    elif not PHONE_RE.match(phone):
        errors.append({"field": "recipient_phone", "code": "INVALID_PHONE_FORMAT"})

    postal_code = str(payload.get("postal_code", "")).strip()
    if not POSTAL_RE.match(postal_code):
        errors.append({"field": "postal_code", "code": "INVALID_POSTAL_CODE"})

    qty = payload.get("ordered_qty")
    if not isinstance(qty, int) or qty <= 0:
        errors.append({"field": "ordered_qty", "code": "INVALID_QUANTITY"})

    if errors:
        return 422, {
            "status": "REJECTED_422",
            "order_id": order_id or None,
            "errors": errors,
        }

    return 200, {
        "status": "ACCEPTED",
        "order_id": order_id,
        "message": "Payload satisfies WMS dispatch contract.",
    }


class WMSApp:
    """In-memory state backing the mock WMS HTTP server."""

    def __init__(self, seed: int = 42) -> None:
        _, fulfillments = build_dataset(seed=seed)
        self.fulfillments = fulfillments
        self.by_order: dict[str, list[dict[str, Any]]] = {}
        for row in fulfillments:
            self.by_order.setdefault(row["order_id"], []).append(row)

    def handle_get(self, path: str) -> tuple[int, dict[str, Any]]:
        clean = path.split("?", 1)[0].rstrip("/")
        if clean == "/v1/health":
            return 200, {
                "status": "ok",
                "service": "mock-wms-api",
                "total_records": len(self.fulfillments),
            }
        if clean == "/v1/fulfillments":
            return 200, {
                "count": len(self.fulfillments),
                "items": self.fulfillments,
            }
        if clean.startswith("/v1/fulfillments/"):
            order_id = clean.split("/v1/fulfillments/", 1)[1]
            matches = self.by_order.get(order_id, [])
            if not matches:
                return 404, {
                    "error": "NOT_FOUND",
                    "order_id": order_id,
                    "message": f"No fulfillment record exists in WMS for {order_id}.",
                }
            return 200, {
                "order_id": order_id,
                "count": len(matches),
                "fulfillments": matches,
            }
        return 404, {"error": "UNKNOWN_ENDPOINT", "path": clean}


def make_handler(app: WMSApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            code, body = app.handle_get(self.path)
            self._send_json(code, body)

        def do_POST(self) -> None:  # noqa: N802
            clean = self.path.split("?", 1)[0].rstrip("/")
            if clean != "/v1/fulfillments/validate":
                self._send_json(404, {"error": "UNKNOWN_ENDPOINT", "path": clean})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                self._send_json(400, {"error": "MALFORMED_JSON"})
                return
            code, body = validate_dispatch_payload(payload)
            self._send_json(code, body)

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, status_code: int, body: dict[str, Any]) -> None:
            encoded = json.dumps(body, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the mock WMS REST API.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8089)
    args = parser.parse_args()

    app = WMSApp()
    server = HTTPServer((args.host, args.port), make_handler(app))
    print(f"Mock WMS API listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
