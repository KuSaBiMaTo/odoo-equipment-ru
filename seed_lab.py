"""Заполнение новой учебной базы при запуске через консоль Odoo."""
from datetime import timedelta
from odoo import fields
from odoo.tools.translate import load_language


if not env['res.lang'].search_count([('code', '=', 'ru_RU')]):
    load_language(env.cr, 'ru_RU')


def create_user(login, name, groups):
    users = env['res.users']
    existing = users.search([('login', '=', login)], limit=1)
    if existing:
        return existing
    return users.create({
        'name': name, 'login': login, 'password': 'lab2026', 'lang': 'ru_RU',
        'group_ids': [(6, 0, [env.ref(group).id for group in groups])],
    })


employee = create_user('employee1', 'Сотрудник 1', [
    'edu_equipment.group_employee', 'edu_helpdesk.group_helpdesk_user'])
employee2 = create_user('employee2', 'Сотрудник 2', [
    'edu_equipment.group_employee', 'edu_helpdesk.group_helpdesk_user'])
keeper = create_user('keeper', 'Кладовщик', ['edu_equipment.group_keeper'])
specialist = create_user('specialist1', 'Специалист 1', ['edu_helpdesk.group_helpdesk_specialist'])
specialist2 = create_user('specialist2', 'Специалист 2', ['edu_helpdesk.group_helpdesk_specialist'])
manager = create_user('manager', 'Руководитель', [
    'edu_equipment.group_manager', 'edu_helpdesk.group_helpdesk_manager'])

company = env.ref('base.main_company')
if company.name == 'My Company':
    company.name = 'Учебная организация'

assets = env['edu.equipment.asset'].with_user(manager)
loans = env['edu.equipment.loan']
today = fields.Date.today()

if not assets.search_count([]):
    for number, name, category, location, purpose, state, borrower in [
        ('EQ-001', 'Dell Latitude 5450', 'computer', 'Склад ИТ-оборудования', 'Дистанционное обучение', 'issued', employee),
        ('EQ-002', 'Epson EB-FH52', 'peripheral', 'Переговорная', 'Презентация проекта', 'approved', employee2),
        ('EQ-003', 'Logitech C920', 'peripheral', 'Склад ИТ-оборудования', 'Онлайн-встреча', 'requested', employee),
        ('EQ-004', 'TP-Link Archer AX55', 'network', 'Сетевой шкаф', 'Проверка маршрутизатора', 'returned', employee2),
        ('EQ-005', 'Lenovo ThinkPad E14', 'computer', 'Склад ИТ-оборудования', 'Временное рабочее место', 'rejected', employee),
    ]:
        asset = assets.create({
            'name': name, 'inventory_number': number, 'category': category, 'location': location,
        })
        loan = loans.with_user(borrower).create({
            'name': purpose, 'asset_id': asset.id, 'due_date': today + timedelta(days=7),
        })
        if state in ('approved', 'issued', 'returned'):
            loan.with_user(manager).action_approve()
        if state in ('issued', 'returned'):
            loan.with_user(keeper).write({'state': 'issued', 'issue_condition': 'Исправное'})
        if state == 'returned':
            loan.with_user(keeper).write({'state': 'returned', 'return_condition': 'В комплекте, исправное'})
        if state == 'rejected':
            loan.with_user(manager).action_reject()

tickets = env['edu.helpdesk.ticket']
if not tickets.with_user(manager).search_count([]):
    for subject, category, priority, state, requester, assignee in [
        ('Ошибка подключения к VPN', 'network', 'high', 'progress', employee, specialist),
        ('Установка драйвера принтера', 'hardware', 'normal', 'resolved', employee2, specialist2),
        ('ERP недоступна', 'software', 'critical', 'assigned', employee, specialist),
        ('Доступ к новой учётной записи', 'access', 'low', 'new', employee2, specialist2),
        ('Настройка почты', 'software', 'low', 'closed', employee, specialist),
    ]:
        ticket = tickets.with_user(requester).create({
            'name': subject, 'description': 'Учебное обращение в службу поддержки',
            'category_id': env.ref('edu_helpdesk.category_' + category).id,
            'priority': priority,
        })
        if state != 'new':
            ticket.with_user(manager).write({'assignee_id': assignee.id})
            ticket.with_user(manager).action_assign()
        if state in ('progress', 'resolved', 'closed'):
            ticket.with_user(assignee).action_start()
        if state in ('resolved', 'closed'):
            ticket.with_user(assignee).action_resolve()
        if state == 'closed':
            ticket.with_user(manager).action_close()

env.cr.commit()
print('Учебная база заполнена.')
