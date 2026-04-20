# -*- coding: utf-8 -*-
"""
mrp_production.py (fan_warranty)
=================================
Extends mrp.production to auto-create a warranty when an MO completes.

Load order guaranteed by Odoo's dependency resolver:
  fan_qc_control loads first  → QC gatekeeper is the inner super() call
  fan_warranty   loads second → warranty creation wraps around it

Full call chain on "Mark as Done":
  fan_warranty.button_mark_done()
    → super()
        → fan_qc_control.button_mark_done()
            → _fan_qc_assert_cleared()   [UserError if QC missing/failed]
            → super() → Odoo core        [MO transitions to 'done']
    ← returns to fan_warranty
    → _create_warranty_if_eligible()     [only if state == 'done']

end_date FIX — why we pass it explicitly
─────────────────────────────────────────
fan.warranty.end_date is a stored computed field with required=True.
Odoo enforces required=True as a DB NOT NULL during the INSERT, which fires
BEFORE the @api.depends recompute populates end_date.  Omitting end_date
from the create() vals therefore raises a ValidationError even though the
compute would have set it correctly a moment later.

Fix: calculate end_date in Python here and include it in the vals dict.
fan.warranty.create() also pre-fills it as a second line of defense.
"""

from datetime import date as date_cls

from dateutil.relativedelta import relativedelta

from odoo import _, fields, models

_WARRANTY_MONTHS = 12


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    # ── Relational + smart-button fields ──────────────────────────────────────

    warranty_ids = fields.One2many(
        comodel_name='fan.warranty',
        inverse_name='production_id',
        string='Warranties',
    )
    warranty_count = fields.Integer(
        string='Warranties',
        compute='_compute_warranty_count',
    )

    def _compute_warranty_count(self):
        for mo in self:
            mo.warranty_count = len(mo.warranty_ids)

    # ── Smart Button action ───────────────────────────────────────────────────

    def action_open_warranties(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Warranties — %s') % self.name,
            'res_model': 'fan.warranty',
            'view_mode': 'tree,form',
            'domain': [('production_id', '=', self.id)],
            'context': {'default_production_id': self.id},
            'target': 'current',
        }

    # ── Warranty auto-creation hook ───────────────────────────────────────────

    def button_mark_done(self):
        """
        QC gatekeeper runs inside super(). If QC is absent or failed a
        UserError is raised there and we never reach the warranty creation.
        When super() returns, the MO is guaranteed to be in state 'done'
        with a passing QC record on record.
        """
        result = super().button_mark_done()
        for mo in self.filtered(lambda m: m.state == 'done'):
            mo._create_warranty_if_eligible()
        return result

    def _create_warranty_if_eligible(self):
        """
        Creates a fan.warranty in 'active' state for the just-completed MO.

        Guards
        ------
        • Product must be serial/lot tracked (untracked → no SN → no warranty)
        • lot_producing_id must be set
        • Idempotency: skip if a warranty for this (lot, MO) pair already exists

        end_date is calculated here explicitly and included in the vals dict.
        See module docstring for why this is required.
        """
        self.ensure_one()

        if self.product_id.tracking not in ('serial', 'lot'):
            return

        lot = self.lot_producing_id
        if not lot:
            return

        # Idempotency — safe against wizard retries and edge-cases
        if self.env['fan.warranty'].search_count(
            [('lot_id', '=', lot.id), ('production_id', '=', self.id)]
        ):
            return

        # Link the passing QC record for full traceability
        qc = self.env['fan.qc.check'].search(
            [('production_id', '=', self.id),
             ('lot_id', '=', lot.id),
             ('qc_passed', '=', True)],
            limit=1,
        )

        today = fields.Date.today()                              # date object
        end_date = today + relativedelta(months=_WARRANTY_MONTHS)

        self.env['fan.warranty'].create({
            'state':            'active',
            'production_id':    self.id,
            'lot_id':           lot.id,
            'product_id':       self.product_id.id,
            'qc_check_id':      qc.id if qc else False,
            'start_date':       today,
            'duration_months':  _WARRANTY_MONTHS,
            'end_date':         end_date,   # ← explicit: satisfies NOT NULL before INSERT
        })
