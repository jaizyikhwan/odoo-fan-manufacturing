# -*- coding: utf-8 -*-
from odoo import api, fields, models

NOISE_LIMIT_DB = 60.0  # maximum acceptable noise level in dB


class FanQcCheck(models.Model):
    """
    Stores a single quality-control inspection result for one finished unit
    (identified by its serial number / stock.lot) within a Manufacturing Order.
    """
    _name = 'fan.qc.check'
    _description = 'Fan Quality Control Check'
    _order = 'production_id, lot_id'
    _rec_name = 'display_name'

    # ── Links ─────────────────────────────────────────────────────────────────

    production_id = fields.Many2one(
        comodel_name='mrp.production',
        string='Manufacturing Order',
        required=True,
        ondelete='cascade',
        index=True,
    )

    # Stored so the Odoo 17 OWL evaluator can resolve it without dot-traversal.
    # Also used as the anchor for building allowed_lot_ids.
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        compute='_compute_product_id',
        store=True,
        readonly=True,
    )

    # ── Lot filtering ─────────────────────────────────────────────────────────
    #
    # WHY a computed Many2many instead of a domain expression?
    # ─────────────────────────────────────────────────────────
    # Odoo 17's OWL/JS expression evaluator cannot traverse relations.
    # Expressions like:
    #   domain="[('id', 'in', production_id.lot_producing_id.id)]"
    # raise "Cannot read properties of undefined" in the browser.
    #
    # The solution is to compute the allowed set server-side and expose it
    # as a plain Many2many field. The domain then becomes a simple ID-list
    # check: [('id', 'in', allowed_lot_ids)] — fully OWL-safe.
    #
    # The set includes:
    #   • lot_producing_id — the SN currently being produced (pre-fill source)
    #   • move_finished_ids.move_line_ids.lot_id — SNs from completed backorders
    #
    allowed_lot_ids = fields.Many2many(
        comodel_name='stock.lot',
        compute='_compute_allowed_lot_ids',
        string='Allowed Serial Numbers',
    )

    lot_id = fields.Many2one(
        comodel_name='stock.lot',
        string='Serial Number',
        required=True,
        ondelete='restrict',
        index=True,
        help='Serial number of the finished unit being inspected.',
    )

    # ── Inspection criteria ───────────────────────────────────────────────────

    visual_check = fields.Selection(
        selection=[('pass', 'Pass'), ('fail', 'Fail')],
        string='Visual Check',
        required=True,
        default='fail',
    )
    motor_test = fields.Selection(
        selection=[('pass', 'Pass'), ('fail', 'Fail')],
        string='Motor Test',
        required=True,
        default='fail',
    )
    noise_level = fields.Float(
        string='Noise Level (dB)',
        required=True,
        default=0.0,
        help='Measured noise level in decibels. Must be <= 60 dB to pass.',
    )

    # ── Computed state ────────────────────────────────────────────────────────

    qc_passed = fields.Boolean(
        string='QC Passed',
        compute='_compute_qc_passed',
        store=True,
    )
    display_name = fields.Char(
        compute='_compute_display_name',
        store=True,
    )

    # ── Notes / inspector ─────────────────────────────────────────────────────

    inspector_id = fields.Many2one(
        comodel_name='res.users',
        string='Inspector',
        default=lambda self: self.env.user,
    )
    notes = fields.Text(string='Notes')
    inspection_date = fields.Datetime(
        string='Inspection Date',
        default=fields.Datetime.now,
    )

    # ── Computes ──────────────────────────────────────────────────────────────

    @api.depends('production_id.product_id')
    def _compute_product_id(self):
        for rec in self:
            rec.product_id = rec.production_id.product_id

    @api.depends('production_id', 'production_id.lot_producing_id',
                 'production_id.move_finished_ids.move_line_ids.lot_id')
    def _compute_allowed_lot_ids(self):
        """
        Builds the set of serial/lot numbers that are valid choices for this
        QC record, based on the linked Manufacturing Order.

        Includes both the lot currently being produced (lot_producing_id) and
        any lots already committed to finished move lines (from previous
        backorder cycles on the same MO).
        """
        for rec in self:
            mo = rec.production_id
            if not mo:
                rec.allowed_lot_ids = self.env['stock.lot']
                continue

            # Lots already recorded in finished stock move lines (backorders)
            lots = mo.move_finished_ids.move_line_ids.lot_id

            # The SN currently being produced — not yet in move lines
            if mo.lot_producing_id:
                lots = lots | mo.lot_producing_id

            rec.allowed_lot_ids = lots

    @api.depends('visual_check', 'motor_test', 'noise_level')
    def _compute_qc_passed(self):
        for rec in self:
            rec.qc_passed = (
                rec.visual_check == 'pass'
                and rec.motor_test == 'pass'
                and rec.noise_level <= NOISE_LIMIT_DB
            )

    @api.depends('production_id.name', 'lot_id.name')
    def _compute_display_name(self):
        for rec in self:
            mo = rec.production_id.name or '?'
            lot = rec.lot_id.name or '?'
            rec.display_name = f'QC / {mo} / {lot}'

    # ── Onchange: auto-fill lot from MO ──────────────────────────────────────

    @api.onchange('production_id')
    def _onchange_production_id(self):
        """
        When the MO is selected (or changes), automatically pre-fill the
        Serial Number field with the MO's current lot_producing_id.

        This fires both when:
          • A new QC record is created manually (operator picks the MO)
          • The form is opened via the Smart Button (production_id is set
            from context, which triggers this onchange on form load)
        """
        for rec in self:
            if rec.production_id and rec.production_id.lot_producing_id:
                rec.lot_id = rec.production_id.lot_producing_id
            else:
                rec.lot_id = False
