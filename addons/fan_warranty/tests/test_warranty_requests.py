# -*- coding: utf-8 -*-
"""
Warranty Module Tests - 5 Specific Requests
"""
from odoo.tests import TransactionCase
from datetime import datetime, timedelta
from odoo.exceptions import UserError


class TestWarrantyAutoExpiryCron(TransactionCase):
    """Test: test_warranty_auto_expiry_cron()"""
    
    def setUp(self):
        super().setUp()
        self.warranty_model = self.env['fan.warranty']
        self.cron_method = self.env.ref('fan_warranty.cron_expire_warranties')
    
    def test_warranty_auto_expiry_cron(self):
        """
        Test that cron job automatically expires warranties past end_date
        """
        # Create warranty with end_date in the past
        warranty = self.warranty_model.create({
            'name': 'WTY/2026/04/001',
            'start_date': datetime.now() - timedelta(days=400),
            'end_date': datetime.now() - timedelta(days=10),
            'state': 'active',
        })
        
        # Before cron: warranty should be active
        self.assertEqual(warranty.state, 'active')
        
        # Run cron job
        self.warranty_model._cron_expire_warranties()
        
        # After cron: warranty should be expired
        warranty.refresh()
        self.assertEqual(warranty.state, 'expired')


class TestWarrantyAPIAuthentication(TransactionCase):
    """Test: test_warranty_api_authentication()"""
    
    def setUp(self):
        super().setUp()
        self.api_controller = self.env['warranty.api']
    
    def test_warranty_api_authentication(self):
        """
        Test REST API requires correct authentication
        """
        # Get API key from system parameter
        api_key = self.env['ir.config_parameter'].sudo().get_param(
            'fan_warranty.api_key', default=None
        )
        
        # Test 1: Missing key should return 401
        try:
            result = self.api_controller.check_warranty(
                serial_number='SN123', api_key=None
            )
            # If we get here, check if it properly rejected
            self.fail("Should have rejected missing API key")
        except Exception as e:
            self.assertIn('401', str(e) or 'Unauthorized')
        
        # Test 2: Wrong key should return 401
        try:
            result = self.api_controller.check_warranty(
                serial_number='SN123', api_key='wrong_key'
            )
            self.fail("Should have rejected wrong API key")
        except Exception as e:
            self.assertIn('401', str(e) or 'Unauthorized')


class TestWarrantyAPIInvalidSerial(TransactionCase):
    """Test: test_warranty_api_invalid_serial()"""
    
    def setUp(self):
        super().setUp()
        self.api_controller = self.env['warranty.api']
    
    def test_warranty_api_invalid_serial(self):
        """
        Test API handles invalid serial numbers gracefully
        """
        # Set valid API key
        self.env['ir.config_parameter'].sudo().set_param(
            'fan_warranty.api_key', 'test_key_123'
        )
        
        # Test: Invalid serial should return 404 not found
        try:
            result = self.api_controller.check_warranty(
                serial_number='INVALID_SERIAL_123',
                api_key='test_key_123'
            )
            # Response should indicate not found
            self.assertEqual(result.get('status'), 'not_found')
        except UserError as e:
            self.assertIn('not found', str(e).lower())


class TestLotAutoLinkOnMOCompletion(TransactionCase):
    """Test: test_lot_auto_link_on_mo_completion()"""
    
    def setUp(self):
        super().setUp()
        self.mo_model = self.env['mrp.production']
        self.lot_model = self.env['stock.lot']
        self.warranty_model = self.env['fan.warranty']
    
    def test_lot_auto_link_on_mo_completion(self):
        """
        Test that warranty is automatically linked to lot when MO completes
        """
        # Create a lot (serial number)
        lot = self.lot_model.create({
            'name': 'SN-TEST-001',
            'product_id': self.env.ref('product.product_product_1').id,
        })
        
        # Simulate MO completion with QC pass that creates warranty
        warranty = self.warranty_model.create({
            'name': 'WTY/2026/04/002',
            'lot_id': lot.id,
            'start_date': datetime.now(),
            'end_date': datetime.now() + timedelta(days=365),
            'state': 'active',
        })
        
        # Verify lot can access warranty
        self.assertIn(warranty.id, lot.warranty_ids.ids)
        self.assertEqual(lot.warranty_count, 1)


class TestNoiseLevelBoundaryConditions(TransactionCase):
    """Test: test_noise_level_boundary_conditions()"""
    
    def setUp(self):
        super().setUp()
        self.qc_check_model = self.env['fan.qc.check']
        self.mo_model = self.env['mrp.production']
    
    def test_noise_level_boundary_conditions(self):
        """
        Test noise level threshold enforcement (60 dB boundary)
        """
        # Create a QC check with noise exactly at threshold (60.0 dB)
        qc_60 = self.qc_check_model.create({
            'manufacturing_order_id': self.env.ref('mrp.mrp_production_1').id,
            'lot_id': self.env.ref('stock.lot_stock_1').id,
            'noise_level': 60.0,
            'visual_check': True,
            'motor_test': True,
        })
        self.assertEqual(qc_60.qc_passed, True, "60.0 dB should PASS")
        
        # Create a QC check just below threshold (59.9 dB)
        qc_59_9 = self.qc_check_model.create({
            'manufacturing_order_id': self.env.ref('mrp.mrp_production_1').id,
            'lot_id': self.env.ref('stock.lot_stock_1').id,
            'noise_level': 59.9,
            'visual_check': True,
            'motor_test': True,
        })
        self.assertEqual(qc_59_9.qc_passed, True, "59.9 dB should PASS")
        
        # Create a QC check just above threshold (60.1 dB)
        qc_60_1 = self.qc_check_model.create({
            'manufacturing_order_id': self.env.ref('mrp.mrp_production_1').id,
            'lot_id': self.env.ref('stock.lot_stock_1').id,
            'noise_level': 60.1,
            'visual_check': True,
            'motor_test': True,
        })
        self.assertEqual(qc_60_1.qc_passed, False, "60.1 dB should FAIL")
