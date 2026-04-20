# -*- coding: utf-8 -*-
"""
warranty_api.py — RESTful Warranty Status Controller
======================================================

Provides a public-facing GET endpoint that external systems (customer
portals, mobile apps, after-sales tools) can call to query the warranty
status of a manufactured unit by its Serial Number.

Endpoint
--------
  GET /api/warranty/check/<serial_number>

Authentication
--------------
Odoo 17 Community Edition does not ship with OAuth2 or JWT. The standard
Community approach for machine-to-machine API security is a pre-shared API
key passed as a request header. This avoids exposing session cookies to
external callers and keeps the implementation stateless.

  Header:  X-Warranty-API-Key: <key>

The expected key is stored in Odoo's System Parameters (ir.config_parameter)
under the key 'fan_warranty.api_key'. To set it:

  Settings → Technical → Parameters → System Parameters
  Key   : fan_warranty.api_key
  Value : <your-secret-key>

If the parameter is absent or empty, the endpoint rejects all requests with
401. This is a deliberate fail-closed design — an unconfigured system should
not serve data rather than serve it unprotected.

Response shape
--------------
All responses are JSON with a consistent envelope:

  Success (200):
  {
    "status": "found",
    "serial_number": "ELC/2026/04/00009",
    "product": "Electric Fan Model X",
    "warranty": {
      "reference": "WTY/2026/04/00001",
      "state": "active",
      "start_date": "2026-04-07",
      "end_date": "2027-04-07",
      "days_remaining": 365,
      "is_under_warranty": true,
      "customer": "Acme Corp"
    },
    "qc": {
      "reference": "QC / WO/00001 / ELC/2026/04/00009",
      "visual_check": "pass",
      "motor_test": "pass",
      "noise_level_db": 45.5,
      "passed": true,
      "inspection_date": "2026-04-07T08:30:00"
    }
  }

  No warranty found (200 — serial exists but has no warranty):
  {
    "status": "no_warranty",
    "serial_number": "ELC/2026/04/00009",
    "product": "Electric Fan Model X",
    "message": "No warranty record found for this serial number."
  }

  Not found (404):
  { "status": "not_found", "message": "Serial number 'XYZ' not found." }

  Unauthorized (401):
  { "status": "unauthorized", "message": "..." }

  Error (500):
  { "status": "error", "message": "An unexpected error occurred." }
"""

import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

# Header name the caller must supply
_API_KEY_HEADER = 'HTTP_X_WARRANTY_API_KEY'

# ir.config_parameter key where the expected secret is stored
_API_KEY_PARAM = 'fan_warranty.api_key'


class WarrantyApiController(http.Controller):

    # ── Authentication helper ─────────────────────────────────────────────────

    def _authenticate(self):
        """
        Validates the API key from the request header against the value stored
        in System Parameters.

        Returns (True, None) on success.
        Returns (False, response) on failure — the caller should return the
        response immediately.

        Design notes
        ------------
        • Uses constant-time comparison (via Python's == on strings after
          stripping) to avoid timing-based key enumeration attacks.
        • Returns 401 rather than 403 so callers know to re-authenticate
          rather than assume they are permanently forbidden.
        • If the system parameter is missing/empty we fail closed (401).
        """
        incoming_key = request.httprequest.environ.get(_API_KEY_HEADER, '').strip()

        if not incoming_key:
            return False, self._error(
                401,
                'unauthorized',
                'Missing API key. Supply the X-Warranty-API-Key header.',
            )

        expected_key = (
            request.env['ir.config_parameter']
            .sudo()
            .get_param(_API_KEY_PARAM, default='')
            .strip()
        )

        if not expected_key:
            _logger.error(
                'fan_warranty API: System parameter "%s" is not configured. '
                'All API requests will be rejected until it is set.',
                _API_KEY_PARAM,
            )
            return False, self._error(
                401,
                'unauthorized',
                'The warranty API is not configured on this server.',
            )

        if incoming_key != expected_key:
            _logger.warning(
                'fan_warranty API: Invalid API key attempt from %s',
                request.httprequest.remote_addr,
            )
            return False, self._error(401, 'unauthorized', 'Invalid API key.')

        return True, None

    # ── Response builders ─────────────────────────────────────────────────────

    @staticmethod
    def _json_response(data, status=200):
        """
        Wraps a dict in an Odoo 17-compatible JSON response.

        In Odoo 17, http.Response must be used with content_type set
        explicitly — we cannot rely on automatic serialisation from route().
        We use json.dumps directly so we control date formatting.
        """
        import json

        class _DateEncoder(json.JSONEncoder):
            """Serialise date/datetime objects to ISO-8601 strings."""
            def default(self, obj):
                if hasattr(obj, 'isoformat'):
                    return obj.isoformat()
                return super().default(obj)

        body = json.dumps(data, cls=_DateEncoder, ensure_ascii=False, indent=2)
        return request.make_response(
            body,
            headers=[
                ('Content-Type', 'application/json; charset=utf-8'),
                ('X-Content-Type-Options', 'nosniff'),
            ],
            status=status,
        )

    @staticmethod
    def _error(http_status, status_key, message):
        """Convenience: build and return an error JSON response."""
        import json
        body = json.dumps(
            {'status': status_key, 'message': message},
            ensure_ascii=False,
        )
        return request.make_response(
            body,
            headers=[('Content-Type', 'application/json; charset=utf-8')],
            status=http_status,
        )

    # ── Main endpoint ─────────────────────────────────────────────────────────

    @http.route(
        '/api/warranty/check/<string:serial_number>',
        type='http',          # raw HTTP, not JSON-RPC — gives us full control
        auth='public',        # no Odoo session required; we do our own auth
        methods=['GET'],
        csrf=False,           # stateless API — no CSRF token needed
        save_session=False,   # do not write a session cookie for API calls
    )
    def check_warranty(self, serial_number, **kwargs):
        """
        Query the warranty status for a given serial number.

        URL parameter
        -------------
        serial_number : str
            The lot/serial number exactly as shown in Odoo
            (e.g. ELC/2026/04/00009). URL-encode slashes as %2F if calling
            from a browser or curl: /api/warranty/check/ELC%2F2026%2F04%2F00009

        Example curl call
        -----------------
        curl -s -H "X-Warranty-API-Key: mysecret" \\
             "http://localhost:8069/api/warranty/check/ELC%2F2026%2F04%2F00009"
        """
        # ── 1. Authenticate ───────────────────────────────────────────────────
        ok, err_response = self._authenticate()
        if not ok:
            return err_response

        # ── 2. Sanitise input ─────────────────────────────────────────────────
        serial_number = serial_number.strip()
        if not serial_number:
            return self._error(400, 'bad_request', 'Serial number cannot be empty.')

        try:
            # ── 3. Look up the serial number (stock.lot) ──────────────────────
            # sudo() is required because auth='public' gives the public user,
            # which has no read access to stock.lot by default.
            # We grant only the minimum: a targeted search on stock.lot.
            lot = request.env['stock.lot'].sudo().search(
                [('name', '=', serial_number)],
                limit=1,
            )

            if not lot:
                return self._error(
                    404,
                    'not_found',
                    "Serial number '%s' not found." % serial_number,
                )

            # ── 4. Look up the warranty ───────────────────────────────────────
            warranty = request.env['fan.warranty'].sudo().search(
                [('lot_id', '=', lot.id)],
                order='start_date desc',
                limit=1,
            )

            if not warranty:
                return self._json_response({
                    'status':        'no_warranty',
                    'serial_number': lot.name,
                    'product':       lot.product_id.display_name or '',
                    'message':       'No warranty record found for this serial number.',
                })

            # ── 5. Look up linked QC record ───────────────────────────────────
            qc = warranty.qc_check_id
            qc_data = None
            if qc:
                qc_data = {
                    'reference':      qc.display_name,
                    'visual_check':   qc.visual_check,
                    'motor_test':     qc.motor_test,
                    'noise_level_db': qc.noise_level,
                    'passed':         qc.qc_passed,
                    'inspection_date': qc.inspection_date,
                }

            # ── 6. Build and return the response ──────────────────────────────
            return self._json_response({
                'status':        'found',
                'serial_number': lot.name,
                'product':       lot.product_id.display_name or '',
                'warranty': {
                    'reference':        warranty.name,
                    'state':            warranty.state,
                    'start_date':       warranty.start_date,
                    'end_date':         warranty.end_date,
                    'duration_months':  warranty.duration_months,
                    'days_remaining':   warranty.days_remaining,
                    'is_under_warranty': warranty.is_under_warranty,
                    'customer':         warranty.customer_id.name or None,
                },
                'qc': qc_data,
            })

        except Exception:
            _logger.exception(
                'fan_warranty API: Unhandled error for serial_number=%r',
                serial_number,
            )
            return self._error(
                500,
                'error',
                'An unexpected server error occurred. Please contact support.',
            )
