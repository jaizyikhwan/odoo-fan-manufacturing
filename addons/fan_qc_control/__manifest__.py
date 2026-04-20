# -*- coding: utf-8 -*-
{
    'name': 'Fan QC Control — Quality Gatekeeper',
    'version': '17.0.1.0.0',
    'category': 'Manufacturing',
    'summary': 'Blocks MO completion until all serial-number QC checks pass.',
    'author': 'Electronic Manufacturing ERP',
    'depends': ['mrp', 'stock'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/fan_qc_check_views.xml',
        'views/mrp_production_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
