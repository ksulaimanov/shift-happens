# Что нужно фронтенду от бэкенда

Файл ведёт фронтенд. Если появится `docs/api-new.md`, его контракт главнее. До тех пор фронтенд работает по описанию ниже, а при ответе 404 или 405 на эти пути использует локальный мок в `frontend/src/api/requests.ts` (тот же контракт, данные в localStorage браузера).

## Ошибки

Желательный формат тела ошибки: `{"detail": {"code": "request_not_found", "message": "Заявка не найдена"}}` (допустим и `{"code": ..., "message": ...}`). Фронтенд переводит ошибку по `code` (ключ `error.<code>` в словарях), иначе показывает `message`. Сейчас бэкенд отдаёт `detail` строкой, это тоже работает: показывается русский текст без перевода.

## Сброс демо

`POST /api/admin/reset` (commandant, manager) без тела. Ответ `{"status": "ok"}`. Делает то же, что `scripts/reset_demo.py`.

## Заявки на обслуживание

Категории (`category`): `plumbing`, `electricity`, `heating`, `door_lock`, `furniture`, `other`. Статусы (`status`): `new`, `in_progress`, `done`, `rejected`.

Объект заявки:

```json
{
  "id": 7, "camp": "Пионерский лагерь", "corpus": "П1", "room_number": "П1-201",
  "author": {"tabno": "1002", "fio": "Орозбеков Жаныбек"},
  "category": "plumbing", "description": "Течёт кран", "urgent": true,
  "status": "new", "assignee": null, "comment": null,
  "created_at": "2026-12-10T09:30:00Z",
  "history": [{"at": "2026-12-10T09:30:00Z", "status": "new", "by": "Орозбеков Жаныбек", "comment": null}]
}
```

| Метод | Путь | Роль | Описание |
|---|---|---|---|
| POST | `/api/requests` | worker | `{category, description, urgent}`. Комната, лагерь и автор берутся из проживания и токена. Ошибка, если у вахтовика нет комнаты |
| GET | `/api/me/requests` | worker | Свои заявки, новые сверху |
| GET | `/api/requests?status=&urgent=` | commandant, manager | Заявки своего лагеря (у руководителя оба) |
| POST | `/api/requests/{id}/take` | commandant | `{assignee}`: статус `in_progress`, исполнитель |
| POST | `/api/requests/{id}/done` | commandant | `{}`: статус `done` |
| POST | `/api/requests/{id}/reject` | commandant | `{comment}`: статус `rejected` |

Ответ действий: обновлённый объект заявки. После каждого действия автору приходит уведомление.

## Уведомления вахтовика

Объект: `{"id": 3, "code": "request_done", "text": "7", "read": false, "created_at": "...", "request_id": 7}`. Коды: `request_in_progress`, `request_done`, `request_rejected`. Поле `text` фронтенд подставляет в переведённую строку `notification.<code>`; для остальных кодов показывает `text` как есть.

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/notifications` | Свои уведомления, новые сверху. Опрос раз в 30 секунд |
| POST | `/api/notifications/{id}/read` | Отметить прочитанным |
| POST | `/api/notifications/read-all` | Отметить все |
