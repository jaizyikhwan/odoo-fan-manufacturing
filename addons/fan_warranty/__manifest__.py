# -*- coding: utf-8 -*-
{
    'name': 'Fan Warranty Management',
    'version': '17.0.1.2.0',
    'category': 'Manufacturing',
    'summary': 'Warranty tracking for manufactured fans, with REST API and OWL Dashboard.',
    'author': 'Electronic Manufacturing ERP',
    'depends': [
        'fan_qc_control',
        'mrp',
        'stock',
        'mail',
        'web',          # required for OWL / asset bundle access
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/fan_warranty_views.xml',
        'views/mrp_production_views.xml',
        'views/stock_lot_views.xml',
        'views/dashboard_action.xml',   # ir.actions.client + menuitem
    ],

    # ── Frontend assets ────────────────────────────────────────────────────
    #
    # Odoo 17 uses a bundle-based asset system. All JS / XML / SCSS files
    # that need to run in the backend must be added to 'web.assets_backend'.
    #
    # LOAD ORDER within the bundle matters:
    #   1. SCSS first  — styles must exist before the component renders
    #   2. XML second  — OWL template must be registered before JS imports it
    #   3. JS last     — component code runs after templates are available
    #
    # The /** @odoo-module **/ directive at the top of the JS file tells
    # Odoo's bundler to treat it as an ES module (import/export syntax).
    # Without that directive the file is treated as a legacy script.
    #
    'assets': {
        'web.assets_backend': [
            # 1. Styles
            'fan_warranty/static/src/scss/warranty_dashboard.scss',
            # 2. OWL XML templates
            'fan_warranty/static/src/xml/warranty_dashboard.xml',
            # 3. OWL JS component
            'fan_warranty/static/src/js/warranty_dashboard.js',
        ],
    },

    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
