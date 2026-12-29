import json

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'en_US'})
    # Начальные категории помечены noupdate. Меняем только исходные названия.
    for xml_id, source, label in (
        ('category_software', 'Software', 'Программное обеспечение'),
        ('category_hardware', 'Hardware', 'Оборудование'),
        ('category_network', 'Network', 'Сеть'),
        ('category_access', 'Access Management', 'Управление доступом'),
    ):
        category = env.ref(f'edu_helpdesk.{xml_id}', raise_if_not_found=False)
        # При прежнем включении translate исходная подпись могла сохранить
        # сериализованный русский перевод вместе с английским текстом.
        previous_storage_value = json.dumps({'ru_RU': label}, ensure_ascii=False) + source + '{}'
        if category and category.name in (source, previous_storage_value):
            category.name = label
