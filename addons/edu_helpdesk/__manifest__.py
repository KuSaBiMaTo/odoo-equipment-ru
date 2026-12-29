{
    'name': 'Учебная служба поддержки',
    'version': '19.0.1.1.1',
    'summary': 'Обращения в поддержку и контроль сроков',
    'author': 'A. Sokolov',
    'category': 'Services',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'security/helpdesk_security.xml',
        'security/ir.model.access.csv',
        'data/category_data.xml',
        'views/helpdesk_views.xml',
    ],
    'application': True,
    'installable': True,
}
