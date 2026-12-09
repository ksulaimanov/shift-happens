# Контракт новых API (шаг 0)

Это контракт для фронтенда — пути, формы запросов/ответов и коды ошибок уже зафиксированы и реализованы как рабочие заглушки (базовый happy path). Полная бизнес-логика (история статусов, автоматические уведомления, тесты, демо-данные) — отдельная задача, формы ответов меняться не будут.

## Формат ошибок

Все эндпоинты из этого документа отвечают ошибкой в виде:

```json
{"code": "МАШИННЫЙ_КОД", "message": "Текст по-русски для пользователя"}
```

Фронт переключает поведение/текст по `code`, `message` можно показывать как есть. Это **новый** формат, старые эндпоинты (`/api/shifts/upload`, `/api/approvals/*`, `/api/allocation/*`, `/api/occupancy`, `/api/sport/*`, `/auth/login`) его **не используют** — у них свой существующий формат (`{"detail": "..."}` или `{"errors": [...]}`), не трогаем.

Известные коды ошибок: `FOREIGN_CAMP` (403), `BAD_CATEGORY`/`BAD_URGENCY`/`BAD_STATUS`/`EMPTY_DESCRIPTION` (422), `NO_ACTIVE_STAY` (409), `BAD_TRANSITION` (409), `NOT_FOUND` (404), `ALREADY_UPLOADED` (409, появится у сабагента B для `/api/shifts/upload`, но в старом формате `{"errors":[...]}`, см. ниже).

## Заявки на обслуживание

Категории (`category` — машинный код, `category_label` — русская подпись, которую отдаёт сервер):

| code | label |
|---|---|
| `plumbing` | Сантехника и горячая вода |
| `electricity` | Электричество |
| `heating` | Отопление |
| `door` | Дверь и замок |
| `furniture` | Мебель |
| `other` | Другое |

`urgency`: `normal` \| `urgent`. `status`: `new` → `in_progress` → `done`, либо `new`/`in_progress` → `rejected`. `done` и `rejected` — терминальные, обратный переход или прыжок через статус — `409 BAD_TRANSITION`.

### `POST /api/requests` — роль `worker`

Лагерь и комната подставляются из текущего проживания автора (на дату `DEMO_TODAY`), в теле их передавать не нужно.

Запрос:
```json
{"category": "plumbing", "description": "Течёт кран", "urgency": "urgent"}
```
`urgency` необязателен, по умолчанию `"normal"`.

Ответ `201`:
```json
{
  "id": 1, "camp": "Пионерский лагерь", "room": "П1-201",
  "author_tabno": "1002", "author_fio": "Орозбеков Жаныбек",
  "category": "plumbing", "category_label": "Сантехника и горячая вода",
  "description": "Течёт кран", "urgency": "urgent", "status": "new",
  "assignee": null, "commandant_comment": null,
  "created_at": "2026-12-09T11:31:24.876404", "updated_at": "2026-12-09T11:31:24.876411",
  "history": []
}
```

`history` — дополнение к контракту: список переходов статуса (из
`RequestStatusEvent`), новые записи снизу, каждая запись
`{"status": "...", "comment": "...", "changed_by": "9001", "created_at": "..."}`.
Пустой список, пока статус заявки ни разу не менялся (создание заявки само
не попадает в историю).

Если у автора нет активного проживания сегодня — `409 {"code": "NO_ACTIVE_STAY", "message": "У вас нет активного проживания сегодня — заявку можно подать только из своей комнаты"}`.

### `GET /api/me/requests` — роль `worker`

Список своих заявок, новые сверху. Ответ — массив объектов в форме выше.

### `GET /api/requests?camp=&status=` — роли `commandant`, `manager`

Комендант видит только свой лагерь (`camp` в query для него не обязателен и не может указывать другой лагерь — иначе `403 FOREIGN_CAMP`); руководитель без `camp` видит все заявки, с `camp` — сужает выборку. `status` — опциональный фильтр по одному из статусов. Ответ — массив объектов в форме выше.

### `PATCH /api/requests/{id}` — роль `commandant` (только своего лагеря)

Запрос (любое подмножество полей):
```json
{"status": "in_progress", "assignee": "Сантехник Асан", "commandant_comment": "Придём после обеда"}
```

Ответ `200` — обновлённый объект заявки в той же форме. Ошибки: `404 NOT_FOUND`, `403 FOREIGN_CAMP` (заявка другого лагеря), `409 BAD_TRANSITION` (недопустимый переход статуса).

При каждой смене `status` сервер пишет строку в историю (`request_status_events`: request_id, status, comment, changed_by, created_at — виден через поле `history` заявки) и создаёт `WorkerNotification` автору заявки (`kind: "request_status_changed"`).

## Уведомления вахтовику

### `GET /api/me/notifications` — роль `worker`

Ответ — массив, новые сверху:
```json
[{"id": 1, "kind": "stay_approved", "text": "Комендант подтвердил ваше размещение: П1-201-1", "payload": null, "is_read": false, "created_at": "..."}]
```

`kind` (зафиксированные значения, создаёт сабагент A): `stay_approved`, `stay_rejected`, `request_status_changed`, `booking_cancelled`. `payload` — JSON-строка с деталями (например, `{"stay_id": 42, "bed_code": "П1-201-1"}`) либо `null`, фронт может не парсить, просто показывать `text`.

### `GET /api/me/notifications/unread-count` — роль `worker`

```json
{"unread_count": 3}
```

### `POST /api/me/notifications/{id}/read` — роль `worker`

```json
{"id": 1, "is_read": true}
```
`404 NOT_FOUND`, если уведомление не найдено или принадлежит другому пользователю.

Создание уведомлений: `approve`/`reject` в `app/routers/approvals.py` (после `approve_stay`/`reject_stay`) создают `stay_approved`/`stay_rejected`; `PATCH /api/requests/{id}` создаёт `request_status_changed` при каждой смене статуса. Отмена записи на занятие (`DELETE /api/sport/bookings/{id}`) уведомление не создаёт — этот эндпоинт позволяет вахтовику отменить только свою собственную запись, и уведомлять человека о действии, которое он только что совершил сам, не несёт пользы; `kind: "booking_cancelled"` зарезервирован на случай, если появится отмена не самим вахтовиком (инструктор/реорганизация занятия).

## Сброс демо

### `POST /api/admin/reset` — роли `commandant`, `manager`

Полностью повторяет `scripts/reset_demo.py`: очищает все таблицы и грузит исходные данные заново. Используется кнопкой «Сбросить демо» в интерфейсе — закрывает P0 из `docs/audit.md` («жюри не может сбросить состояние без терминала»).

Ответ `200`:
```json
{"status": "ok", "message": "Демо-данные сброшены к исходному состоянию"}
```

Без тела запроса. Доступен не только `manager`, но и `commandant` — любой из них может подготовить стенд к своему тесту.

## `GET /api/occupancy?camp=` — дополнено (роли `commandant`, `manager`)

Существовавший эндпоинт, форма `buildings` не менялась. В `rooms[]` добавлены поля, нужные для шахматки:

```json
{
  "buildings": [{"corpus": "П1", "camp": "Пионерский лагерь", "total_beds": 60, "occupied": 47, "pending": 0, "free": 13, "under_repair_rooms": 0, "under_repair_beds": 0}],
  "rooms": [
    {
      "room_number": "П1-101", "corpus": "П1", "floor": 1, "capacity": 1,
      "status": "работает", "female_floor": false,
      "residents": [
        {"bed_code": "П1-101-1", "tabno": "1082", "fio": "Чотонов Мелис", "shift": "Дневная",
         "check_in": "2026-12-01", "check_out": "2026-12-16", "approval_status": "approved"}
      ]
    }
  ]
}
```

Новые поля в `rooms[]`: `floor` (этаж), `capacity` (мест в комнате). Новые поля в каждом `residents[]`: `bed_code`, `shift`, `check_in`, `check_out` (раньше были только `tabno`/`fio`/`approval_status`). Пустая комната — `"residents": []`.

## Файлы

- Модели: `backend/app/models/orm.py` (`RequestTicket`, `RequestStatusEvent`, `WorkerNotification`), экспортированы из `backend/app/models/__init__.py`.
- Формат ошибок: `backend/app/errors.py` (`ApiError`), обработчик зарегистрирован в `backend/app/main.py`.
- Роутеры: `backend/app/routers/requests.py`, `backend/app/routers/notifications.py`, `backend/app/routers/admin.py`.
- `backend/app/routers/occupancy.py` — дополнен (не переписан).
