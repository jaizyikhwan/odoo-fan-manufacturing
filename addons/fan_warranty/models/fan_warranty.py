# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class FanWarranty(models.Model):
    """
    Warranty card for a finished electronic unit.

    Lifecycle
    ---------
    draft   → active   : confirmed by QA / shipping team
    active  → expired  : automated action when end_date < today (or manual)
    active  → voided   : manually voided (DOA, fraud, etc.)
    any     → draft    : reset (manager only)

    A warranty is created automatically by MrpProduction._create_warranty_if_eligible()
    when the MO is marked Done and the QC check for that serial number passed.

    ROOT CAUSE NOTE — end_date / required constraint
    ─────────────────────────────────────────────────
    end_date is a stored computed field.  Odoo's ORM runs the INSERT first,
    then fires @api.depends computes.  But required=True enforces a DB NOT NULL
    check at INSERT time — before the compute runs — so automated create() calls
    that omit end_date in their vals dict raise a ValidationError.

    Fix applied at two levels for defense in depth:
      1. _create_warranty_if_eligible() explicitly calculates and passes end_date
         in the vals dict, so the value is present before the INSERT.
      2. create() here pre-fills end_date if a caller omits it but supplies
         start_date + duration_months — protecting every future caller.
    """
    _name = 'fan.warranty'
    _description = 'Fan Product Warranty'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc, name'
    _rec_name = 'name'

    # ── Identity ──────────────────────────────────────────────────────────────

    name = fields.Char(
        string='Warranty Reference',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ('draft',   'Draft'),
            ('active',  'Active'),
            ('expired', 'Expired'),
            ('voided',  'Voided'),
        ],
        string='Status',
        default='draft',
        required=True,
        tracking=True,
    )

    # ── Links ─────────────────────────────────────────────────────────────────

    production_id = fields.Many2one(
        comodel_name='mrp.production',
        string='Manufacturing Order',
        readonly=True,
        ondelete='restrict',
        index=True,
        tracking=True,
    )
    lot_id = fields.Many2one(
        comodel_name='stock.lot',
        string='Serial Number',
        required=True,
        readonly=True,
        ondelete='restrict',
        index=True,
        tracking=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        required=True,
        readonly=True,
        ondelete='restrict',
        tracking=True,
    )
    qc_check_id = fields.Many2one(
        comodel_name='fan.qc.check',
        string='QC Record',
        readonly=True,
        ondelete='set null',
        help='The passing QC inspection that qualified this unit for warranty.',
    )

    # ── Customer ──────────────────────────────────────────────────────────────

    customer_id = fields.Many2one(
        comodel_name='res.partner',
        string='Customer',
        tracking=True,
        index=True,
    )

    # ── Dates ─────────────────────────────────────────────────────────────────

    start_date = fields.Date(
        string='Warranty Start',
        required=True,
        default=fields.Date.today,
        tracking=True,
    )
    end_date = fields.Date(
        string='Warranty End',
        required=True,
        compute='_compute_end_date',
        store=True,
        readonly=False,     # allow manual override after creation
        tracking=True,
    )
    duration_months = fields.Integer(
        string='Duration (months)',
        required=True,
        default=12,
        tracking=True,
    )
    days_remaining = fields.Integer(
        string='Days Remaining',
        compute='_compute_days_remaining',
        help='Remaining warranty days. Display only — not stored.',
    )
    is_under_warranty = fields.Boolean(
        string='Under Warranty',
        compute='_compute_days_remaining',
        help='True when state=active and end_date is in the future.',
    )

    # ── Notes ─────────────────────────────────────────────────────────────────

    notes = fields.Text(string='Internal Notes')

    # ── Computes ──────────────────────────────────────────────────────────────

    @api.depends('start_date', 'duration_months')
    def _compute_end_date(self):
        for rec in self:
            if rec.start_date and rec.duration_months:
                rec.end_date = rec.start_date + relativedelta(
                    months=rec.duration_months
                )
            else:
                rec.end_date = False

    def _compute_days_remaining(self):
        today = fields.Date.today()
        for rec in self:
            if rec.end_date and rec.state == 'active':
                delta = (rec.end_date - today).days
                rec.days_remaining = max(delta, 0)
                rec.is_under_warranty = delta > 0
            else:
                rec.days_remaining = 0
                rec.is_under_warranty = False

    # ── ORM overrides ─────────────────────────────────────────────────────────

    @api.model_create_multi
    def create(self, vals_list):
        """
        Two things happen here beyond the standard create:

        1. Sequence assignment — generates WTY/YYYY/MM/NNNNN references.

        2. end_date pre-fill (the bug fix) — if a caller supplies start_date
           and duration_months but omits end_date, we calculate it in Python
           before the INSERT so the NOT NULL constraint is satisfied.

           WHY THIS IS NECESSARY:
           Stored computed fields are populated by a post-INSERT recompute
           triggered by the ORM.  required=True on a stored field enforces a
           DB NOT NULL check during the INSERT itself — before the recompute
           runs.  Supplying end_date explicitly in the vals dict is the only
           way to satisfy both constraints simultaneously.
        """
        for vals in vals_list:
            # ① Sequence
            if vals.get('name', 'New') == 'New':
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('fan.warranty')
                    or 'New'
                )

            # ② Pre-fill end_date if missing but derivable
            if not vals.get('end_date'):
                start = vals.get('start_date')
                months = vals.get('duration_months', 12)
                if start:
                    # start may arrive as a string ('YYYY-MM-DD') or a date obj
                    if isinstance(start, str):
                        from datetime import date
                        y, m, d = start.split('-')
                        start = date(int(y), int(m), int(d))
                    vals['end_date'] = start + relativedelta(months=months)

        return super().create(vals_list)

    # ── State transitions ─────────────────────────────────────────────────────

    def action_activate(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only Draft warranties can be activated.'))
        self.write({'state': 'active'})

    def action_expire(self):
        """Mark as expired. Called manually or by the daily cron."""
        self.filtered(lambda r: r.state == 'active').write({'state': 'expired'})

    def action_void(self):
        for rec in self:
            if rec.state == 'voided':
                raise UserError(_('This warranty is already voided.'))
        self.write({'state': 'voided'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    # ── Scheduled action helper ───────────────────────────────────────────────

    @api.model
    def _cron_expire_warranties(self):
        """
        Triggered daily by ir.cron.
        Transitions all active warranties whose end_date has passed to 'expired'.
        """
        today = fields.Date.today()
        expired = self.search([
            ('state', '=', 'active'),
            ('end_date', '<', today),
        ])
        expired.action_expire()
