from datetime import timedelta
from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestEquipment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        def user(login, group):
            return cls.env['res.users'].create({
                'name': login, 'login': login,
                'group_ids': [(6, 0, [cls.env.ref('edu_equipment.' + group).id])],
            })
        cls.employee = user('equipment_test_employee', 'group_employee')
        cls.other = user('equipment_test_other', 'group_employee')
        cls.keeper = user('equipment_test_keeper', 'group_keeper')
        cls.manager = user('equipment_test_manager', 'group_manager')
        cls.assets = cls.env['edu.equipment.asset'].with_user(cls.manager)
        cls.asset = cls.assets.create({
            'name': 'Учебный ноутбук', 'inventory_number': 'TEST-001', 'location': 'Учебная аудитория',
        })
        cls.loans = cls.env['edu.equipment.loan']
        cls.loan = cls.loans.with_user(cls.employee).create({
            'name': 'Обучение', 'asset_id': cls.asset.id,
            'due_date': fields.Date.today() + timedelta(days=5),
        })

    def test_inventory(self):
        self.assertEqual(self.asset.availability, 'available')
        self.assertEqual(self.asset.inventory_number, 'TEST-001')

    def test_request_creation(self):
        self.assertEqual(self.loan.state, 'requested')
        self.assertEqual(self.loan.requester_id, self.employee)

    def test_approval(self):
        self.loan.with_user(self.manager).action_approve()
        self.assertEqual(self.loan.state, 'approved')

    def test_issue(self):
        self.loan.with_user(self.manager).action_approve()
        self.loan.with_user(self.keeper).action_issue()
        self.assertEqual(self.loan.state, 'issued')
        self.assertTrue(self.loan.issued_at)
        self.assertEqual(self.asset.availability, 'issued')

    def test_return(self):
        self.loan.with_user(self.manager).action_approve()
        self.loan.with_user(self.keeper).action_issue()
        self.loan.with_user(self.keeper).action_return()
        self.assertEqual(self.loan.state, 'returned')
        self.assertTrue(self.loan.returned_at)
        self.assertEqual(self.asset.availability, 'available')

    def test_rejection(self):
        self.loan.with_user(self.manager).action_reject()
        self.assertEqual(self.loan.state, 'rejected')

    def test_skip_approval(self):
        with self.assertRaises(ValidationError):
            self.loan.with_user(self.manager).action_issue()

    def test_employee_cannot_approve(self):
        with self.assertRaises(AccessError):
            self.loan.with_user(self.employee).action_approve()

    def test_employee_isolation(self):
        self.assertFalse(self.loans.with_user(self.other).search([('id', '=', self.loan.id)]))
        with self.assertRaises(AccessError):
            self.loan.with_user(self.other).read(['name'])

    def test_timestamp_protected(self):
        with self.assertRaises(AccessError):
            self.loan.with_user(self.manager).write({'issued_at': fields.Datetime.now()})

    def test_double_issue(self):
        second = self.loans.with_user(self.other).create({
            'name': 'Другая цель', 'asset_id': self.asset.id,
            'due_date': fields.Date.today() + timedelta(days=5),
        })
        (self.loan | second).with_user(self.manager).action_approve()
        self.loan.with_user(self.keeper).action_issue()
        with self.assertRaises(ValidationError):
            second.with_user(self.keeper).action_issue()

    def test_overdue(self):
        self.loan.with_user(self.manager).action_approve()
        self.loan.with_user(self.keeper).action_issue()
        self.env.cr.execute(
            'UPDATE edu_equipment_loan SET due_date = %s WHERE id = %s',
            [fields.Date.today() - timedelta(days=1), self.loan.id])
        self.loan.invalidate_recordset(['due_date', 'overdue'])
        self.assertTrue(self.loan.overdue)

    def test_invalid_due_date(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.loans.with_user(self.employee).create({
                'name': 'Срок в прошлом', 'asset_id': self.asset.id,
                'due_date': fields.Date.today() - timedelta(days=1),
            })
