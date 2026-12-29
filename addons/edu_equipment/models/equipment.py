from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Equipment(models.Model):
    _name = 'edu.equipment.asset'
    _description = 'Единица оборудования'
    _order = 'inventory_number'

    name = fields.Char(string='Название', required=True)
    inventory_number = fields.Char(string='Инвентарный номер', required=True, copy=False)
    category = fields.Selection([
        ('computer', 'Компьютер'), ('peripheral', 'Периферия'),
        ('network', 'Сетевое оборудование'), ('other', 'Прочее'),
    ], string='Категория', required=True, default='computer')
    location = fields.Char(string='Место хранения', required=True)
    active = fields.Boolean(string='Активно', default=True)
    loan_ids = fields.One2many('edu.equipment.loan', 'asset_id', string='Заявки на выдачу')
    availability = fields.Selection([
        ('available', 'Доступно'), ('issued', 'Выдано'),
    ], string='Доступность', compute='_compute_availability', store=True, compute_sudo=True)

    _inventory_unique = models.Constraint(
        'UNIQUE(inventory_number)', 'Инвентарный номер должен быть уникальным.')

    @api.depends('loan_ids.state')
    def _compute_availability(self):
        for asset in self:
            asset.availability = (
                'issued' if any(loan.state == 'issued' for loan in asset.loan_ids)
                else 'available')

    @api.constrains('active')
    def _check_archive(self):
        for asset in self:
            if not asset.active and asset.sudo().loan_ids.filtered(
                    lambda loan: loan.state in ('approved', 'issued')):
                raise ValidationError(self.env._('Перед архивацией верните оборудование или отклоните согласованные заявки.'))
