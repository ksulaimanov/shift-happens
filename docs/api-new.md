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

Параметр `date=YYYY-MM-DD` (необязательный) показывает заселённость на эту дату, по умолчанию «сегодня» демо-системы (`DEMO_TODAY`); в ответе поле `date`. Выезд из списка не стирает проживание, а заканчивает его накануне даты выезда, поэтому цифры на любую дату согласованы с базой и не падают после загрузки будущей волны.

Новые поля в `rooms[]`: `floor` (этаж), `capacity` (мест в комнате). Новые поля в каждом `residents[]`: `bed_code`, `shift`, `check_in`, `check_out` (раньше были только `tabno`/`fio`/`approval_status`). Пустая комната — `"residents": []`.

## Финальные дополнения (проверка правил, ремонт по заявке)

Контракт зафиксирован до реализации, формы ответов не меняются.

### `GET /api/checks?camp=` — роли `commandant` (только свой лагерь), `manager` (все, `camp` сужает)

Проверка правил по всем проживаниям, включая ожидающие подтверждения.

```json
{
  "checked_at": "2026-12-09T12:00:00Z", "camp": null, "stays_checked": 312,
  "violations": [
    {"code": "BED_OVERLAP", "bed_code": "П1-201-1", "room_number": "П1-201", "corpus": "П1", "camp": "Пионерский лагерь",
     "people": [{"tabno": "1002", "fio": "Орозбеков Жаныбек", "shift": "Дневная", "check_in": "2026-12-05", "check_out": "2026-12-20"}]}
  ]
}
```

Коды нарушений: `BED_OVERLAP` (двое на одной койке в пересекающиеся даты), `SHIFT_MIX` (в комнате дневная и ночная смена одновременно), `GENDER_FLOOR` (женщина вне женского этажа П3 и вне временно женской комнаты П4, либо мужчина на женском этаже или во временно женской комнате), `REPAIR_ROOM` (проживание в комнате на ремонте), `FOREIGN_CAMP` (сотрудник живёт не в своём лагере). `bed_code` может быть `null` для нарушений уровня комнаты (`SHIFT_MIX`). Пустой список `violations` означает «нарушений нет».

### `POST /api/requests/{id}/room-repair` — роль `commandant` (только своего лагеря)

Ставит комнату заявки «на ремонте»; жильцам комнаты (проживания, у которых `check_out` не раньше сегодняшней даты демо) создаёт временные размещения в П4 (`temp_reason: "repair"`, `home_bed` = прежняя койка, `pending_commandant`), каждому вахтовику уведомление `kind: "room_repair"`. В историю заявки пишется событие с комментарием «Комната поставлена на ремонт» (статус заявки не меняется).

```json
{
  "request": {"id": 6, "...": "объект заявки как в POST /api/requests, history обновлена"},
  "room_number": "П1-201", "room_status": "на ремонте",
  "moved": [{"stay_id": 55, "tabno": "1002", "fio": "Орозбеков Жаныбек", "bed_code": "П4-109-2"}],
  "unplaced": [{"tabno": "1003", "fio": "…", "code": "NO_BED_IN_CAMP", "reason": "…", "reason_code": "repair_no_p4", "reason_params": {}}]
}
```

Ошибки: `404 NOT_FOUND` (нет заявки или комнаты), `403 FOREIGN_CAMP`, `409 ROOM_ALREADY_ON_REPAIR`.

### `PATCH /api/rooms/{room_number}/status` — роль `commandant` (только своего лагеря)

Запрос `{"status": "работает"}` или `{"status": "на ремонте"}` (`room_number` в пути, например `П1-201`, кириллица кодируется как обычно). На «на ремонте» делает то же, что `room-repair`, но без заявки. На «работает» строит план возврата через `plan_returns` и создаёт для вернувшихся размещения на койки в этой комнате со статусом `pending_commandant`, уведомление `kind: "room_returned"`.

```json
{"room_number": "П1-201", "room_status": "работает", "moved": [], "unplaced": [],
 "returns": [{"stay_id": 61, "tabno": "1002", "fio": "…", "from_bed": "П4-109-2", "to_bed": "П1-201-1"}]}
```

Для «на ремонте» массив `returns` пустой. Ошибки: `404 NOT_FOUND`, `403 FOREIGN_CAMP`, `422 BAD_STATUS`, `409 ROOM_ALREADY_ON_REPAIR` (уже на ремонте).

Уведомления вахтовику (`GET /api/me/notifications`) получают `reason_code` `room_repair` (параметры `room_number`, `bed_code`) и `room_returned` (`room_number`, `bed_code`).

### Поля, которые добавляются в существующие ответы

- `history[]` заявки: рядом с `changed_by` поле `changed_by_fio` (строка, `null`, если пользователь не найден).
- `GET /api/occupancy` → `rooms[]`: поле `repair_request_id` (id заявки, по которой комнату поставили на ремонт, иначе `null`).
- `GET /api/allocation/latest` до первой загрузки возвращает `200` и тело `null` вместо `404`.
- `POST /api/shifts/upload`: в ответе всегда есть `warnings` (массив, может быть пустым). Если дата заезда загружаемой волны раньше последней загруженной: `{"code": "WAVE_OUT_OF_ORDER", "message": "…", "params": {"loaded_check_in": "2026-12-20", "new_check_in": "2026-12-12"}}`. Это предупреждение, загрузка выполняется.

## Файлы

- Модели: `backend/app/models/orm.py` (`RequestTicket`, `RequestStatusEvent`, `WorkerNotification`), экспортированы из `backend/app/models/__init__.py`.
- Формат ошибок: `backend/app/errors.py` (`ApiError`), обработчик зарегистрирован в `backend/app/main.py`.
- Роутеры: `backend/app/routers/requests.py`, `backend/app/routers/notifications.py`, `backend/app/routers/admin.py`.
- `backend/app/routers/occupancy.py` — дополнен (не переписан).
