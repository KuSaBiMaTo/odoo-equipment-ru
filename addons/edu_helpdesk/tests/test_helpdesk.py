from datetime import timedelta
from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHelpdesk(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        def user(login, group):
            return cls.env['res.users'].create({
                'name': login, 'login': login,
                'group_ids': [(6, 0, [cls.env.ref('edu_helpdesk.group_helpdesk_' + group).id])],
            })
        cls.requester = user('helpdesk_test_requester', 'user')
        cls.other = user('helpdesk_test_other', 'user')
        cls.specialist = user('helpdesk_test_specialist', 'specialist')
        cls.manager = user('helpdesk_test_manager', 'manager')
        cls.ticket = cls.env['edu.helpdesk.ticket'].with_user(cls.requester).create({
            'name': 'Ошибка VPN', 'description': 'Не удаётся подключиться',
            'category_id': cls.env.ref('edu_helpdesk.category_network').id,
            'priority': 'critical',
        })

    def test_initial_state(self):
        self.assertEqual(self.ticket.state, 'new')

    def test_sla_deadline(self):
        self.assertEqual(self.ticket.sla_deadline, self.ticket.create_date + timedelta(hours=4))

    def test_role_restrictions(self):
        with self.assertRaises(AccessError):
            self.ticket.action_close()
        with self.assertRaises(AccessError):
            self.ticket.with_user(self.specialist).write({'assignee_id': self.specialist.id})

    def test_record_rule(self):
        self.assertFalse(self.ticket.with_user(self.other).search([('id', '=', self.ticket.id)]))

    def test_illegal_transition(self):
        with self.assertRaises(ValidationError):
            self.ticket.with_user(self.manager).action_close()

    def test_lifecycle(self):
        manager_ticket = self.ticket.with_user(self.manager)
        manager_ticket.write({'assignee_id': self.specialist.id})
        manager_ticket.action_assign()
        specialist_ticket = self.ticket.with_user(self.specialist)
        specialist_ticket.action_start()
        specialist_ticket.action_resolve()
        self.assertTrue(self.ticket.sudo().resolved_at)
        self.assertEqual(self.ticket.sudo().sla_status, 'met')
        specialist_ticket.action_reopen()
        self.assertFalse(self.ticket.sudo().resolved_at)
        specialist_ticket.action_resolve()
        manager_ticket.action_close()
        self.assertEqual(self.ticket.state, 'closed')

    def test_overdue(self):
        self.env.cr.execute(
            'UPDATE edu_helpdesk_ticket SET sla_deadline = %s WHERE id = %s',
            [fields.Datetime.now() - timedelta(hours=1), self.ticket.id])
        self.ticket.invalidate_recordset(['sla_deadline', 'sla_status'])
        self.assertEqual(self.ticket.sla_status, 'overdue')
