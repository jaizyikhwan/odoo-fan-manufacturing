# tests/test_qc_manufacturing.py

from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError
from odoo.tests import tagged

@tagged('post_install', '-at_install')
class TestQcManufacturingConstraint(TransactionCase):
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        
        uom_unit = cls.env.ref('uom.product_uom_unit')
        
        # 1. PRODUK HARUS TRACKING SERIAL/LOT
        # Jika tidak, _fan_qc_assert_cleared akan di-bypass
        cls.product_finished = cls.env['product.product'].create({
            'name': '[TEST] Fan Assembly Unit (Serial)',
            'type': 'product',
            'tracking': 'serial',  # Wajib untuk memicu Gatekeeper
            'uom_id': uom_unit.id,
            'uom_po_id': uom_unit.id,
        })
        
        cls.product_component = cls.env['product.product'].create({
            'name': '[TEST] Fan Blade Component',
            'type': 'product',
            'uom_id': uom_unit.id,
            'uom_po_id': uom_unit.id,
        })
        
        cls.bom = cls.env['mrp.bom'].create({
            'product_id': cls.product_finished.id,
            'product_tmpl_id': cls.product_finished.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'normal',
            'bom_line_ids': [(0, 0, {
                'product_id': cls.product_component.id,
                'product_qty': 2.0,
            })],
        })

    def setUp(self):
        super().setUp()
        
        # Buat MO
        self.mo = self.env['mrp.production'].create({
            'product_id': self.product_finished.id,
            'product_qty': 1.0,
            'bom_id': self.bom.id,
        })
        self.mo.action_confirm()
        
        # 2. BUAT SERIAL NUMBER
        # Sesuai kodemu, produk serial butuh lot_producing_id
        self.lot = self.env['stock.lot'].create({
            'name': 'SN-TEST-001',
            'product_id': self.product_finished.id,
            'company_id': self.env.company.id,
        })
        
        # Set lot ke MO
        self.mo.write({'lot_producing_id': self.lot.id})

    # -------------------------------------------------------------------------
    # Test Cases
    # -------------------------------------------------------------------------

    def test_01_no_lot_blocks_done(self):
        """MO tanpa lot_producing_id untuk produk serial harus diblokir."""
        self.mo.write({'lot_producing_id': False})
        
        with self.assertRaises(UserError) as exc_context:
            self.mo.button_mark_done()
            
        self.assertIn('No Serial / Lot Number has been set', str(exc_context.exception))

    def test_02_no_qc_blocks_done(self):
        """MO dengan lot tapi tanpa record QC harus diblokir."""
        # Pastikan tidak ada QC
        self.assertFalse(self.mo.qc_check_ids)
        
        with self.assertRaises(UserError) as exc_context:
            self.mo.button_mark_done()
            
        self.assertIn('No QC inspection record found', str(exc_context.exception))

    def test_03_failed_qc_blocks_done(self):
        """QC record ada, tapi salah satu kriteria gagal (misal noise level tinggi)."""
        self.env['fan.qc.check'].create({
            'production_id': self.mo.id,
            'lot_id': self.lot.id,
            'visual_check': 'pass',
            'motor_test': 'pass',
            'noise_level': 75.0, # Gagal karena > 60.0
        })
        
        with self.assertRaises(UserError) as exc_context:
            self.mo.button_mark_done()
            
        error_msg = str(exc_context.exception)
        self.assertIn('FAILED its QC inspection', error_msg)
        self.assertIn('Noise Level', error_msg) # Pesan spesifik kegagalan harus muncul

    def test_04_passed_qc_permits_done(self):
        """QC lengkap dan lulus semua kriteria, MO harus bisa Mark as Done."""
        self.env['fan.qc.check'].create({
            'production_id': self.mo.id,
            'lot_id': self.lot.id,
            'visual_check': 'pass',
            'motor_test': 'pass',
            'noise_level': 55.0, # Lulus
        })
        
        try:
            # Panggil fungsi, jika me-raise error, blok except akan menangkapnya
            self.mo.button_mark_done()
        except UserError as e:
            self.fail(f"Seharusnya bisa Mark as Done karena QC pass, tapi terhalang error: {e}")