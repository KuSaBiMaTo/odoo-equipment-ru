{
    'name': 'Учёт оборудования',
    'version': '19.0.1.1.0',
    'summary': 'Инвентаризация, выдача и возврат оборудования',
    'author': 'A. Sokolov',
    'category': 'Operations',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'security/equipment_security.xml',
        'security/ir.model.access.csv',
        'views/equipment_views.xml',
        'views/loan_views.xml',
        'views/menus.xml',
    ],
    'application': True,
    'installable': True,
}
