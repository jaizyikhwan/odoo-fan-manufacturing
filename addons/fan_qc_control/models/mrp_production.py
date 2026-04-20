# -*- coding: utf-8 -*-
"""
mrp_production.py — QC Gatekeeper + Smart Button action for Odoo 17 Community

HOOK CHOICE: button_mark_done (not _post_inventory)
----------------------------------------------------
_post_inventory fires after the wizard has already set lot_producing_id on the
MO header but BEFORE it writes those values into stock.move.line records.
Reading move_finished_ids.move_line_ids.lot_id at that point returns an empty
set, so the old check always passed vacuously.

button_mark_done is called by BOTH completion paths:
  • Manual "Mark as Done" button  → button_mark_done() directly
  • "Produce All" wizard confirm  → with_context(skip_immediate=True)
                                     .button_mark_done()

At this point lot_producing_id is fully set — it is the correct data source.

SMART BUTTON: Python action (not static XML)
--------------------------------------------
A Python action method allows us to inject runtime values into the context,
specifically default_lot_id = lot_producing_id.id, which is impossible from
a static XML action because Odoo 17's XML context parser cannot dereference
relational fields at render time.
"""

from odoo import _, fields, models
from odoo.exceptions import UserError

_NOISE_LIMIT = 60.0


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    # ── Smart-button fields ───────────────────────────────────────────────────

    qc_check_ids = fields.One2many(
        comodel_name='fan.qc.check',
        inverse_name='production_id',
        string='QC Checks',
    )
    qc_check_count = fields.Integer(
        string='QC Checks',
        compute='_compute_qc_summary',
    )
    qc_all_passed = fields.Boolean(
        string='All QC Passed',
        compute='_compute_qc_summary',
    )

    def _compute_qc_summary(self):
        for mo in self:
            checks = mo.qc_check_ids
            mo.qc_check_count = len(checks)
            mo.qc_all_passed = bool(checks) and all(c.qc_passed for c in checks)

    # ── Smart Button action ───────────────────────────────────────────────────

    def action_open_qc_checks(self):
        """
        Opens the QC Check list/form pre-filtered and pre-populated for this MO.

        Context injected
        ----------------
        default_production_id   Sets the MO on a new QC record automatically.
        default_lot_id          Pre-fills the Serial Number from lot_producing_id.
                                The onchange on fan.qc.check will also fire when
                                the form loads, reinforcing the pre-fill.

        Why a Python method instead of a static XML action?
        Because lot_producing_id.id is a runtime value; XML context strings are
        evaluated as static templates and cannot dereference Many2one sub-fields.
        """
        self.ensure_one()

        ctx = {
            'default_production_id': self.id,
        }
        # Only inject default_lot_id if the MO already has a producing lot;
        # otherwise leave it for the onchange to handle once the user picks the MO.
        if self.lot_producing_id:
            ctx['default_lot_id'] = self.lot_producing_id.id

        return {
            'type': 'ir.actions.act_window',
            'name': _('QC Checks — %s') % self.name,
            'res_model': 'fan.qc.check',
            'view_mode': 'tree,form',
            'domain': [('production_id', '=', self.id)],
            'context': ctx,
            'target': 'current',
        }

    # ── Gatekeeper ────────────────────────────────────────────────────────────

    def button_mark_done(self):
        """
        Intercepts both MO completion paths before any inventory is touched.
        Raises UserError if QC is missing or failed for the producing lot.
        """
        for mo in self:
            self._fan_qc_assert_cleared(mo)
        return super().button_mark_done()

    @staticmethod
    def _fan_qc_assert_cleared(mo):
        """
        Guard rules (applied only to serial/lot-tracked products):

        1. lot_producing_id must be set.
        2. A fan.qc.check record must exist for (MO, lot).
        3. That record must have qc_passed == True.
        """
        if mo.product_id.tracking not in ('serial', 'lot'):
            return

        lot = mo.lot_producing_id
        if not lot:
            raise UserError(
                _(
                    'Quality Control Gatekeeper\n\n'
                    'Manufacturing Order: %(mo)s\n\n'
                    'No Serial / Lot Number has been set. '
                    'Please assign one before marking as Done.'
                ) % {'mo': mo.name}
            )

        qc = mo.env['fan.qc.check'].search(
            [('production_id', '=', mo.id), ('lot_id', '=', lot.id)],
            limit=1,
        )

        if not qc:
            raise UserError(
                _(
                    'Quality Control Gatekeeper\n\n'
                    'Manufacturing Order : %(mo)s\n'
                    'Serial / Lot Number : %(lot)s\n\n'
                    'No QC inspection record found for this unit.\n'
                    'Please create and complete a QC Check before '
                    'marking this Manufacturing Order as Done.'
                ) % {'mo': mo.name, 'lot': lot.name}
            )

        if not qc.qc_passed:
            failures = []
            if qc.visual_check != 'pass':
                failures.append(
                    _('  - Visual Check : %s') % (qc.visual_check or _('not set'))
                )
            if qc.motor_test != 'pass':
                failures.append(
                    _('  - Motor Test   : %s') % (qc.motor_test or _('not set'))
                )
            if qc.noise_level > _NOISE_LIMIT:
                failures.append(
                    _('  - Noise Level  : %.1f dB  (limit: %.1f dB)')
                    % (qc.noise_level, _NOISE_LIMIT)
                )
            raise UserError(
                _(
                    'Quality Control Gatekeeper\n\n'
                    'Manufacturing Order : %(mo)s\n'
                    'Serial / Lot Number : %(lot)s\n\n'
                    'This unit has FAILED its QC inspection:\n%(failures)s\n\n'
                    'Resolve the failing criteria and update the QC record '
                    'before marking this Manufacturing Order as Done.'
                ) % {'mo': mo.name, 'lot': lot.name, 'failures': '\n'.join(failures)}
            )
