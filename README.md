# Лабораторная работа Odoo 19. Вариант 4

Модуль `edu_equipment` реализует инвентаризацию, выдачу и возврат оборудования, а `edu_helpdesk` — учебный пример службы поддержки с SLA.

## Запуск

В PowerShell из корневого каталога проекта (Docker Desktop должен быть запущен):

```powershell
docker compose -p odoo-equipment-lab up -d db
docker compose -p odoo-equipment-lab run --rm odoo odoo -d equipment_lab -i edu_equipment,edu_helpdesk --without-demo=True --stop-after-init --no-http
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding utf8 seed_lab.py | docker compose -p odoo-equipment-lab run --rm -T odoo odoo shell -d equipment_lab --no-http
docker compose -p odoo-equipment-lab up -d odoo
```

Откройте http://localhost:8069/web/login?db=equipment_lab.

Учебные учётные записи в локальной базе:

| Логин | Роль |
|---|---|
| manager | Руководитель учёта оборудования и службы поддержки |
| employee1, employee2 | Сотрудники и заявители службы поддержки |
| keeper | Кладовщик |
| specialist1, specialist2 | Специалисты службы поддержки |

Пароль всех перечисленных учебных пользователей: `lab2026`. Эти учётные данные предназначены для изолированной локальной лаборатории.

## Функции модуля «Оборудование» по ролям

- **Сотрудник** (`employee1`, `employee2`) может просматривать реестр оборудования, создавать заявки с целью выдачи и сроком возврата и отслеживать статус своих заявок.
- **Руководитель** (`manager`) видит все заявки, может согласовать или отклонить их, добавлять и редактировать записи в реестре, а также фиксировать выдачу и возврат.
- **Кладовщик** (`keeper`) видит согласованные, выданные и возвращённые заявки. Он может выдать оборудование по согласованной заявке, принять его обратно и записать состояние при выдаче и возврате.

При выдаче реестр автоматически показывает «Выдано», а после возврата — «Доступно». Даты выдачи и возврата фиксируются автоматически.

Запрещены пропуск согласования, повторная выдача уже выданной единицы, ручное изменение системных дат и дата планового возврата ранее создания заявки.

## Обновление

```powershell
docker compose -p odoo-equipment-lab stop odoo
docker compose -p odoo-equipment-lab run --rm odoo odoo -d equipment_lab -u edu_equipment,edu_helpdesk --stop-after-init --no-http
docker compose -p odoo-equipment-lab up -d odoo
```

## Автоматизированные тесты

В отдельной базе:

```powershell
docker compose -p odoo-equipment-lab run --rm odoo odoo -d equipment_test -i edu_equipment,edu_helpdesk --without-demo=True --test-enable --test-tags /edu_equipment,/edu_helpdesk --stop-after-init --no-http
```

Если база уже создана, замените `-i` на `-u`. В итоговом запуске 20 тестов (13 для учёта оборудования и 7 для службы поддержки) завершились без ошибок.
