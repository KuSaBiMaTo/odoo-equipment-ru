from datetime import timedelta
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class HelpdeskTicket(models.Model):
    _name = 'edu.helpdesk.ticket'
    _description = 'Обращение в поддержку'
    _order = 'create_date desc'

    SLA_HOURS = {'low': 72, 'normal': 48, 'high': 24, 'critical': 4}
    name = fields.Char(string='Тема', required=True)
    description = fields.Text(string='Описание', required=True)
    category_id = fields.Many2one('edu.helpdesk.category', string='Категория',
                                  required=True, ondelete='restrict')
    requester_id = fields.Many2one('res.users', string='Заявитель', required=True, readonly=True,
                                   default=lambda self: self.env.user)
    assignee_id = fields.Many2one('res.users', string='Исполнитель')
    priority = fields.Selection([
        ('low', 'Низкий'), ('normal', 'Обычный'), ('high', 'Высокий'), ('critical', 'Критический'),
    ], string='Приоритет', default='normal', required=True)
    state = fields.Selection([
        ('new', 'Новое'), ('assigned', 'Назначено'), ('progress', 'В работе'),
        ('resolved', 'Решено'), ('closed', 'Закрыто'),
    ], string='Статус', default='new', required=True, readonly=True, group_expand=True)
    sla_deadline = fields.Datetime(string='Срок решения', compute='_compute_sla_deadline', store=True)
    resolved_at = fields.Datetime(string='Дата решения', readonly=True, copy=False)
    sla_status = fields.Selection([
        ('on_time', 'В пределах срока'), ('overdue', 'Просрочка'), ('met', 'Решено в срок'), ('failed', 'Срок нарушен'),
    ], string='Соблюдение срока', compute='_compute_sla_status')

    @api.depends('create_date', 'priority')
    def _compute_sla_deadline(self):
        for ticket in self:
            ticket.sla_deadline = (ticket.create_date or fields.Datetime.now()) + timedelta(
                hours=self.SLA_HOURS[ticket.priority or 'normal'])

    @api.depends('sla_deadline', 'resolved_at')
    def _compute_sla_status(self):
        for ticket in self:
            if not ticket.sla_deadline:
                ticket.sla_status = False
            elif ticket.resolved_at:
                ticket.sla_status = 'met' if ticket.resolved_at <= ticket.sla_deadline else 'failed'
            else:
                ticket.sla_status = 'overdue' if fields.Datetime.now() > ticket.sla_deadline else 'on_time'

    def _manager(self):
        return self.env.user.has_group('edu_helpdesk.group_helpdesk_manager')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if set(vals) & {'create_date', 'create_uid', 'write_date', 'write_uid', 'sla_deadline', 'sla_status'}:
                raise AccessError(self.env._('Системные поля заполняются автоматически.'))
            if not self._manager():
                vals['requester_id'] = self.env.uid
            vals.update(state='new', assignee_id=False, resolved_at=False)
        return super().create(vals_list)

    def write(self, vals):
        manager = self._manager()
        if set(vals) & {'requester_id', 'resolved_at', 'sla_deadline', 'create_date'}:
            raise AccessError(self.env._('Системные поля нельзя изменить.'))
        if not manager:
            specialist = self.env.user.has_group('edu_helpdesk.group_helpdesk_specialist')
            if not specialist or set(vals) - {'state'}:
                raise AccessError(self.env._('Специалист может менять только статус назначенного ему обращения.'))
            if any(ticket.assignee_id != self.env.user for ticket in self):
                raise AccessError(self.env._('Обращение назначено другому исполнителю.'))
        for ticket in self:
            new_state = vals.get('state', ticket.state)
            assignee_id = vals.get('assignee_id', ticket.assignee_id.id)
            if assignee_id and not self.env['res.users'].browse(assignee_id).sudo().has_group(
                    'edu_helpdesk.group_helpdesk_specialist'):
                raise ValidationError(self.env._('Исполнитель должен быть специалистом службы поддержки.'))
            if new_state != 'new' and not assignee_id:
                raise ValidationError(self.env._('Сначала назначьте специалиста.'))
            values = dict(vals)
            if new_state != ticket.state:
                allowed = {
                    'new': ('assigned',), 'assigned': ('progress',),
                    'progress': ('resolved',), 'resolved': ('closed', 'progress'), 'closed': (),
                }
                if new_state not in allowed[ticket.state]:
                    raise ValidationError(self.env._('Недопустимый переход между статусами обращения.'))
                if new_state in ('assigned', 'closed') and not manager:
                    raise AccessError(self.env._('Действие доступно руководителю.'))
                if new_state == 'resolved':
                    values['resolved_at'] = fields.Datetime.now()
                elif new_state == 'progress':
                    values['resolved_at'] = False
            super(HelpdeskTicket, ticket).write(values)
        return True

    def action_assign(self):
        self.write({'state': 'assigned'})

    def action_start(self):
        self.write({'state': 'progress'})

    def action_resolve(self):
        self.write({'state': 'resolved'})

    def action_close(self):
        self.write({'state': 'closed'})

    def action_reopen(self):
        self.write({'state': 'progress'})
