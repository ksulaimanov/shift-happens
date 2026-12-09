# Что нужно фронтенду от бэкенда

Контракт новых эндпоинтов зафиксирован в `docs/api-new.md`, фронтенд работает по нему (адаптер форм в `frontend/src/api/requests.ts`). Если эндпоинта нет вовсе (404 без `code` или 405), включается локальный мок в localStorage. Ниже только то, что осталось до полной картины.

## Работает по api-new.md

Заявки (`POST /api/requests`, `GET /api/me/requests`, `GET /api/requests`, `PATCH /api/requests/{id}`), уведомления вахтовика (`GET /api/me/notifications`, `POST /api/me/notifications/{id}/read`), `POST /api/admin/reset`, `GET /api/occupancy` с `floor`, `capacity`, `bed_code`, `shift`, `check_in`, `check_out`. Шахматка использует эти поля, запасной расчёт вместимости больше не нужен.

## Что ещё нужно

1. **Создание уведомлений.** `PATCH /api/requests/{id}` пока не создаёт `WorkerNotification` автору, поэтому колокольчик вахтовика пуст. Нужны события `request_status_changed`, `stay_approved`, `stay_rejected`, `booking_cancelled` (api-new.md, раздел про сабагента A).
2. **История статусов заявки.** В ответе заявки нет истории. Фронтенд показывает две записи (создана и последнее изменение). Нужно поле `history: [{at, status, by, comment}]` в объекте заявки.
3. **Коды ошибок у старых эндпоинтов.** `/api/shifts/upload`, `/api/approvals/*`, `/api/allocation/*`, `/api/sport/*`, `/auth/login` отдают `{"detail": "..."}` по-русски. Для кыргызского интерфейса нужен `{"code", "message"}`: фронтенд переводит по `code`, без него показывает русский `message`.
4. **Причины расселения.** Поля `reason` в размещениях и `unplaced[].reason` приходят готовым русским текстом. Для перевода нужны машинный код причины и его параметры (корпус, комната, койка) отдельными полями.
5. **Мелочи контракта.** `POST /api/me/notifications/read-all` (сейчас фронтенд отмечает по одному), фильтр `urgency` в `GET /api/requests` (сейчас фильтруется на клиенте).
