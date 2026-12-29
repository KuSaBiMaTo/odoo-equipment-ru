from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class EquipmentLoan(models.Model):
    _name = 'edu.equipment.loan'
    _description = 'Заявка на выдачу оборудования'
    _order = 'create_date desc'

    name = fields.Char(string='Цель выдачи', required=True)
    asset_id = fields.Many2one('edu.equipment.asset', string='Оборудование',
                               required=True, ondelete='restrict')
    requester_id = fields.Many2one('res.users', string='Заявитель', required=True, readonly=True,
                                   default=lambda self: self.env.user)
    due_date = fields.Date(string='Срок возврата', required=True)
    state = fields.Selection([
        ('requested', 'На согласовании'), ('approved', 'Согласована'),
        ('issued', 'Выдано'), ('returned', 'Возвращено'), ('rejected', 'Отклонена'),
    ], string='Статус', default='requested', required=True, readonly=True, copy=False, group_expand=True)
    issued_at = fields.Datetime(string='Дата выдачи', readonly=True, copy=False)
    returned_at = fields.Datetime(string='Дата возврата', readonly=True, copy=False)
    issue_condition = fields.Text(string='Состояние при выдаче', readonly=True, copy=False)
    return_condition = fields.Text(string='Состояние при возврате', readonly=True, copy=False)
    overdue = fields.Boolean(string='Просрочка', compute='_compute_overdue')

    def init(self):
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS edu_equipment_single_issued
            ON edu_equipment_loan (asset_id) WHERE state = 'issued'
        """)

    @api.depends('state', 'due_date')
    def _compute_overdue(self):
        for loan in self:
            loan.overdue = bool(loan.state == 'issued' and loan.due_date
                                and loan.due_date < fields.Date.context_today(loan))

    @api.constrains('due_date', 'create_date')
    def _check_due_date(self):
        for loan in self:
            if loan.due_date and loan.due_date < (loan.create_date or fields.Datetime.now()).date():
                raise ValidationError(self.env._('Срок возврата не может быть раньше даты заявки.'))

    def _manager(self):
        return self.env.user.has_group('edu_equipment.group_manager')

    def _keeper(self):
        return self.env.user.has_group('edu_equipment.group_keeper') or self._manager()

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            if set(vals) & {'create_date', 'create_uid', 'write_date', 'write_uid', 'overdue'}:
                raise AccessError(self.env._('Системные поля заполняются автоматически.'))
            values = dict(vals, requester_id=self.env.uid, state='requested',
                          issued_at=False, returned_at=False,
                          issue_condition=False, return_condition=False)
            prepared.append(values)
        return super().create(prepared)

    def write(self, vals):
        if set(vals) & {'requester_id', 'issued_at', 'returned_at', 'asset_id'}:
            raise AccessError(self.env._('Оборудование, заявитель и даты операций фиксируются системой.'))
        if set(vals) - {'state', 'issue_condition', 'return_condition', 'name', 'due_date'}:
            raise AccessError(self.env._('Это поле нельзя изменить.'))
        for loan in self:
            new_state = vals.get('state', loan.state)
            values = dict(vals)
            if set(vals) & {'name', 'due_date'} and not (
                    self._manager() and loan.state == 'requested'):
                raise AccessError(self.env._('Редактировать заявку до согласования может только руководитель.'))
            if new_state != loan.state:
                allowed = {
                    'requested': ('approved', 'rejected'),
                    'approved': ('issued', 'rejected'),
                    'issued': ('returned',),
                    'returned': (), 'rejected': (),
                }
                if new_state not in allowed[loan.state]:
                    raise ValidationError(self.env._('Недопустимый переход между статусами заявки.'))
                if new_state in ('approved', 'rejected') and not self._manager():
                    raise AccessError(self.env._('Требуется решение руководителя.'))
                if new_state in ('issued', 'returned') and not self._keeper():
                    raise AccessError(self.env._('Выдать или принять оборудование может кладовщик или руководитель.'))
                if new_state == 'approved' and not loan.asset_id.active:
                    raise ValidationError(self.env._('Оборудование в архиве.'))
                if new_state == 'issued':
                    self.env.cr.execute(
                        'SELECT id FROM edu_equipment_asset WHERE id = %s FOR UPDATE',
                        [loan.asset_id.id])
                    existing = self.sudo().search_count([
                        ('asset_id', '=', loan.asset_id.id), ('state', '=', 'issued'),
                        ('id', '!=', loan.id)])
                    if existing or not loan.asset_id.active:
                        raise ValidationError(self.env._('Оборудование недоступно для выдачи.'))
                    values['issued_at'] = fields.Datetime.now()
                if new_state == 'returned':
                    values['returned_at'] = fields.Datetime.now()
            if 'issue_condition' in vals and new_state != 'issued':
                raise ValidationError(self.env._('Состояние при выдаче указывается после выдачи оборудования.'))
            if 'return_condition' in vals and new_state != 'returned':
                raise ValidationError(self.env._('Состояние при возврате указывается после возврата оборудования.'))
            if set(vals) & {'issue_condition', 'return_condition'} and not self._keeper():
                raise AccessError(self.env._('Указать состояние оборудования может кладовщик или руководитель.'))
            super(EquipmentLoan, loan).write(values)
        return True

    def action_approve(self):
        self.write({'state': 'approved'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_issue(self):
        self.write({'state': 'issued'})

    def action_return(self):
        self.write({'state': 'returned'})
