# -*- coding: utf-8 -*-
"""
stock_lot.py (fan_warranty)
============================
Extends stock.lot (Serial Number) so users can see warranties directly
from the Serial Number form — the second visibility surface required by spec.

We add:
  • warranty_ids   — reverse relation to fan.warranty
  • warranty_count — smart-button counter
  • action_open_warranties() — opens the warranty list filtered to this SN
"""

from odoo import _, fields, models


class StockLot(models.Model):
    _inherit = 'stock.lot'

    warranty_ids = fields.One2many(
        comodel_name='fan.warranty',
        inverse_name='lot_id',
        string='Warranties',
    )
    warranty_count = fields.Integer(
        string='Warranties',
        compute='_compute_warranty_count',
    )

    def _compute_warranty_count(self):
        # Use read_group for efficiency — avoids loading full records
        groups = self.env['fan.warranty'].read_group(
            domain=[('lot_id', 'in', self.ids)],
            fields=['lot_id'],
            groupby=['lot_id'],
        )
        count_map = {g['lot_id'][0]: g['lot_id_count'] for g in groups}
        for lot in self:
            lot.warranty_count = count_map.get(lot.id, 0)

    def action_open_warranties(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Warranties — %s') % self.name,
            'res_model': 'fan.warranty',
            'view_mode': 'tree,form',
            'domain': [('lot_id', '=', self.id)],
            'context': {'default_lot_id': self.id},
            'target': 'current',
        }
