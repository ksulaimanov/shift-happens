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

## Мастер (foreman) и живые события

Контракт зафиксирован до реализации, формы ответов не меняются. Схема уже дополнена
(`backend/app/models/orm.py`): `User.department`/`User.shift` (только у `foreman` —
бригада = сотрудники того же `camp`+`department`+`shift`), `Stay.arrival_status`
(`null` | `"arrived"` | `"not_arrived"`), `RequestTicket.filed_by_tabno` (таб. №
мастера, если заявку подал он за сотрудника; `null` при самостоятельной подаче).
Сид: мастер `9002` — бригада «ЗИФ»/«Дневная» в Пионерском лагере (92 человека,
крупнейшее сочетание подразделение+смена в этом лагере).

### `GET /api/foreman/brigade?date=` — роль `foreman`

`date` необязателен, по умолчанию `DEMO_TODAY`.

```json
{
  "date": "2026-12-10",
  "on_site": [{"tabno": "1082", "fio": "Чотонов Мелис", "position": "…", "corpus": "П1",
               "room_number": "П1-101", "bed_code": "П1-101-1", "check_out": "2026-12-16",
               "arrival_status": null}],
  "arriving": [{"tabno": "3001", "fio": "…", "check_in": "2026-12-12", "status": "pending",
                "reason": "…", "corpus": "П4", "room_number": "П4-112", "bed_code": "П4-112-1",
                "stay_id": 668, "arrival_status": null}],
  "departing": [{"tabno": "…", "fio": "…", "check_out": "2026-12-16", "corpus": "П1",
                 "room_number": "П1-101", "bed_code": "П1-101-1"}],
  "counters": {"on_site": 11, "arriving": 3, "pending": 1, "unplaced": 1, "not_arrived": 0}
}
```

`on_site` — бригада с активным `Stay` на `date` (`kind="Сотрудник"`, `check_in<=date<=check_out`).
`arriving`/`departing` — заезды/выезды на 7 дней от `date` включительно. У `arriving`
`status`: `"placed"` (`approval_status="approved"`), `"pending"` (`"pending_commandant"`)
или `"unplaced"` (нет `Stay`, есть запись в `Notification` этой волны с кодом из
unplaced-списка, `reason` = `Notification.message`). **Известное ограничение**: для
unplaced-людей без записи в `сотрудники.csv` (совсем новых) бригаду определить негде
(у `Notification` нет department/shift) — такие записи не попадают в `arriving`
мастера, только в общий «не хватило мест» у коменданта; задокументировать в
`docs/demo.md`, не блокирует демо на сид-данных.

### `POST /api/foreman/arrivals/{stay_id}` — роль `foreman`

```json
{"status": "arrived", "comment": "необязательно"}
```

Только для `Stay` сотрудника своей бригады (`Stay.department`+`Stay.shift`+лагерь
койки совпадают с бригадой) и только при `DEMO_TODAY >= Stay.check_in` (до дня
заезда — `409 TOO_EARLY`). При `"not_arrived"` создаёт `Notification` коменданту
лагеря (`code: "BRIGADE_NOT_ARRIVED"`). Ответ `200`: `{"stay_id": 668, "arrival_status": "not_arrived"}`.
Ошибки: `404 NOT_FOUND`, `403 FOREIGN_BRIGADE`, `409 TOO_EARLY`.

`arrival_status` виден и в `GET /api/occupancy` → `residents[]`, и в шахматке.

### Заявки за бригаду

`POST /api/requests` получает необязательное поле `for_tabno` (только для роли
`foreman`; у `worker` игнорируется/запрещено). Сервер проверяет, что `for_tabno` —
сотрудник бригады мастера с активным проживанием сегодня; `camp`/`room` берутся из
его проживания, `author_tabno`/`author_fio` — его данные, `filed_by_tabno` — таб. №
мастера. Ошибки: `403 FOREIGN_BRIGADE`, `409 NO_ACTIVE_STAY`.

### `GET /api/foreman/requests` — роль `foreman`

Заявки, у которых `camp` = лагерь мастера и `room` — одна из комнат, где сегодня
живёт кто-то из бригады (не только заявки, поданные самими членами бригады — так
видно и старые заявки по той же комнате). Форма ответа — массив объектов заявки,
как в `GET /api/requests`.

### Уведомления мастеру

Переиспользуют `WorkerNotification` (получатель — любой `tabno`, не только
вахтовик): `kind` `"brigade_unplaced"` (член бригады не разместился),
`"brigade_stay_approved"`/`"brigade_stay_rejected"` (комендант решил по временному
размещению члена бригады), `"brigade_request_done"` (заявка по комнате бригады
сменила статус). Создаются рядом с существующими хуками в `approvals.py`/
`requests.py`/при загрузке волны — туда же, где уже создаются `stay_approved`/
`request_status_changed` для `worker`.

### `GET /api/events?token=` — SSE, роль любая

`EventSource` не умеет слать заголовки — токен передаётся в query. Ответ —
`text/event-stream`, по одному событию на лагерь получателя (`manager` — все лагеря,
остальные роли — только свой). Heartbeat `: ping\n\n` каждые 15 секунд, чтобы
прокси/браузер не закрывали соединение по тайм-ауту.

Формат события:
```
event: wave_uploaded
data: {"camp": "Пионерский лагерь", "run_id": 7}

```

Типы событий (минимум): `wave_uploaded`, `approval_decided`, `repair_started`,
`repair_returned`, `request_changed`, `booking_changed`, `attendance_marked`,
`arrival_marked`, `demo_reset`. `demo_reset` уходит во все лагеря сразу (после
`POST /api/admin/reset`). Шина — in-memory pub/sub в одном процессе (`publish(event_type, camp, payload)`);
работает только при одном worker-процессе uvicorn — это и так единственный
режим запуска в `run.sh`/`run.bat`, отдельно уточнять не нужно.

Фронтенд переподключается сам при обрыве и не ждёт события дольше 30 секунд —
это его часть контракта (поведение `EventSource` при сетевых сбоях), на бэкенде
от этого ничего не требуется сверх самого потока.

## Файлы

- Модели: `backend/app/models/orm.py` (`RequestTicket`, `RequestStatusEvent`, `WorkerNotification`), экспортированы из `backend/app/models/__init__.py`.
- Формат ошибок: `backend/app/errors.py` (`ApiError`), обработчик зарегистрирован в `backend/app/main.py`.
- Роутеры: `backend/app/routers/requests.py`, `backend/app/routers/notifications.py`, `backend/app/routers/admin.py`.
- `backend/app/routers/occupancy.py` — дополнен (не переписан).
