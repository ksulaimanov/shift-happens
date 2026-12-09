# Проверка кыргызского перевода

Файл создаёт `node scripts/ky_review.mjs`, руками не правится. Источники строк: `frontend/src/i18n/common.ts` и `frontend/src/pages/<роль>/strings.ts`. Это черновой перевод, его нужно проверить носителю языка.

Всего ключей: 363. Переведено: 363. Без кыргызского перевода: 0.

## Ключи без кыргызского перевода

Таких ключей нет.

## Все строки

| Ключ | Русский | Кыргызский |
|---|---|---|
| `app.name` | Альянс Алтын | Альянс Алтын |
| `camp.Лагерь 2700` | Лагерь 2700 | 2700 лагери |
| `camp.Пионерский лагерь` | Пионерский лагерь | Пионер лагери |
| `commandant.appr.approved` | {fio}: размещение подтверждено, {where} | {fio}: жайгаштыруу бекитилди, {where} |
| `commandant.appr.arrow` | переезд в | которулуу |
| `commandant.appr.busy` | Выполняется | Аткарылууда |
| `commandant.appr.confirm` | Подтвердить | Бекитүү |
| `commandant.appr.decision` | Решение | Чечим |
| `commandant.appr.empty` | Очередь пуста | Кезек бош |
| `commandant.appr.emptyHint` | Нет размещений, ожидающих подтверждения. | Бекитүүнү күткөн жайгаштыруу жок. |
| `commandant.appr.from` | Откуда | Кайдан |
| `commandant.appr.homeBed` | закреплённая койка | бекитилген төшөк |
| `commandant.appr.loading` | Загрузка очереди | Кезек жүктөлүүдө |
| `commandant.appr.noBed` | Койки нет | Төшөк жок |
| `commandant.appr.noHome.default` | место не закреплено | орун бекитилген эмес |
| `commandant.appr.noHome.female_floor_full` | женский этаж П3 заполнен | П3 аялдар кабаты толду |
| `commandant.appr.noHome.new_employee` | новый сотрудник | жаңы кызматкер |
| `commandant.appr.noReason` | не указана | көрсөтүлгөн эмес |
| `commandant.appr.prevBed` | прежняя койка | мурунку төшөк |
| `commandant.appr.proposed` | предложено | сунушталды |
| `commandant.appr.reason` | Причина: {reason} | Себеби: {reason} |
| `commandant.appr.reject` | Отклонить | Четке кагуу |
| `commandant.appr.rejectedNew` | {fio}: отказ принят, новое предложение, {where}, ожидает подтверждения | {fio}: баш тартуу кабыл алынды, жаңы сунуш, {where}, бекитүүнү күтүүдө |
| `commandant.appr.rejectedUnplaced` | {fio}: отказ принят, места не нашлось. {reason} | {fio}: баш тартуу кабыл алынды, орун табылган жок. {reason} |
| `commandant.appr.repairRoom` | Комната на ремонте | Бөлмө ремонттоодо |
| `commandant.appr.title` | Подтверждения размещений | Жайгаштырууларды бекитүү |
| `commandant.appr.to` | Куда | Кайда |
| `commandant.appr.where` | корпус {corpus}, комната {room}, койка {bed} | {corpus} корпусу, {room} бөлмөсү, {bed} төшөгү |
| `commandant.appr.whereRoom` | корпус {corpus}, комната {room} | {corpus} корпусу, {room} бөлмөсү |
| `commandant.cat.door_lock` | Дверь и замок | Эшик жана кулпу |
| `commandant.cat.electricity` | Электрика | Электр |
| `commandant.cat.furniture` | Мебель | Эмерек |
| `commandant.cat.heating` | Отопление | Жылытуу |
| `commandant.cat.other` | Другое | Башка |
| `commandant.cat.plumbing` | Сантехника | Сантехника |
| `commandant.chess.allCorpora` | Все корпуса | Бардык корпустар |
| `commandant.chess.approval` | Статус | Статус |
| `commandant.chess.approvalOk` | Подтверждено | Бекитилген |
| `commandant.chess.approvalPending` | Ожидает подтверждения | Бекитүүнү күтүүдө |
| `commandant.chess.bed` | Койка {n} | {n}-төшөк |
| `commandant.chess.bedFree` | Свободна | Бош |
| `commandant.chess.bedRepair` | Койка выведена из обращения | Төшөк колдонуудан чыгарылган |
| `commandant.chess.beds` | Коек: {n} | Төшөк: {n} |
| `commandant.chess.camp` | Лагерь | Лагерь |
| `commandant.chess.close` | Закрыть карточку комнаты | Бөлмө карточкасын жабуу |
| `commandant.chess.corpusFilter` | Фильтр по корпусу | Корпус боюнча чыпка |
| `commandant.chess.dates` | Даты | Күндөрү |
| `commandant.chess.datesUnknown` | даты не указаны | күндөрү көрсөтүлгөн эмес |
| `commandant.chess.empty` | Нет данных по корпусам | Корпустар боюнча маалымат жок |
| `commandant.chess.emptyHint` | Для выбранного лагеря корпуса не найдены. Проверьте данные расселения. | Тандалган лагерь үчүн корпустар табылган жок. Жайгаштыруу маалыматын текшериңиз. |
| `commandant.chess.estimated` | Бэкенд пока не отдаёт вместимость комнат: число коек в комнатах оценено по данным корпуса. Свободные места по корпусу в сумме совпадают с таблицей заселённости. | Бэкенд бөлмөлөрдүн батыруучулугун азырынча бербейт: бөлмөлөрдөгү төшөктөрдүн саны корпустун маалыматы боюнча бааланды. Корпус боюнча бош орундардын жыйындысы толуулук таблицасы менен дал келет. |
| `commandant.chess.female` | Женский этаж | Аялдар кабаты |
| `commandant.chess.femaleMark` | Ж | А |
| `commandant.chess.fio` | ФИО | Аты-жөнү |
| `commandant.chess.floor` | Этаж {n} | {n}-кабат |
| `commandant.chess.legend` | Условные обозначения | Шарттуу белгилер |
| `commandant.chess.noBeds` | Койки не заведены | Төшөктөр киргизилген эмес |
| `commandant.chess.residents` | жильцов: {n} | жашоочу: {n} |
| `commandant.chess.room` | Комната {name} | {name} бөлмөсү |
| `commandant.chess.roomRepair` | Комната на ремонте | Бөлмө ремонттоодо |
| `commandant.chess.roomWorks` | Комната работает | Бөлмө иштейт |
| `commandant.chess.shift` | Смена | Смена |
| `commandant.chess.shiftUnknown` | смена не указана | смена көрсөтүлгөн эмес |
| `commandant.chess.tabno` | Таб. № | Таб. № |
| `commandant.chess.tabnoShort` | таб. № {n} | таб. № {n} |
| `commandant.chess.taken` | занято {n} из {total} | {total} ичинен {n} ээленген |
| `commandant.chess.title` | Шахматка коек | Төшөктөр схемасы |
| `commandant.col.bed` | Койка | Төшөк |
| `commandant.col.camp` | Лагерь | Лагерь |
| `commandant.col.corpus` | Корпус | Корпус |
| `commandant.col.employee` | Сотрудник | Кызматкер |
| `commandant.col.fio` | ФИО | Аты-жөнү |
| `commandant.col.free` | Свободно | Бош |
| `commandant.col.occupied` | Занято | Ээленген |
| `commandant.col.pending` | Ожидает | Күтүүдө |
| `commandant.col.reason` | Причина | Себеби |
| `commandant.col.repair` | На ремонте (коек) | Ремонттогу (төшөк) |
| `commandant.col.room` | Комната | Бөлмө |
| `commandant.col.tabno` | Таб. № | Таб. № |
| `commandant.col.total` | Всего мест | Бардыгы орун |
| `commandant.col.type` | Тип размещения | Жайгаштыруу түрү |
| `commandant.corpus` | Корпус {name} | {name} корпусу |
| `commandant.kpi.pendingHint` | решает комендант | комендант чечет |
| `commandant.kpi.placed` | Заселено | Жайгаштырылды |
| `commandant.kpi.placedHint` | размещения подтверждены | жайгаштыруулар бекитилди |
| `commandant.kpi.unplacedHint` | нужны ручные решения | кол менен чечүү керек |
| `commandant.loading` | Загрузка данных | Маалымат жүктөлүүдө |
| `commandant.occ.collapse` | Скрыть жильцов | Жашоочуларды жашыруу |
| `commandant.occ.emptyRoom` | Комната пуста | Бөлмө бош |
| `commandant.occ.emptyRooms` | Пустых комнат: {n} | Бош бөлмөлөр: {n} |
| `commandant.occ.expand` | Показать жильцов | Жашоочуларды көрсөтүү |
| `commandant.occ.noCorpora` | Корпуса не найдены | Корпустар табылган жок |
| `commandant.occ.noMatches` | Ничего не найдено. Проверьте написание ФИО или табельный номер. | Эч нерсе табылган жок. Аты-жөнүн жазылышын же табель номерин текшериңиз. |
| `commandant.occ.noResidents` | В корпусе сейчас нет жильцов. | Корпуста азыр жашоочу жок. |
| `commandant.occ.note` | Места в комнатах на ремонте не входят в «Всего мест». Ожидающие подтверждения койки зарезервированы, но не считаются занятыми. | Ремонттогу бөлмөлөрдөгү орундар «Бардыгы орун» ичине кирбейт. Бекитүүнү күткөн төшөктөр сакталган, бирок ээленген деп эсептелбейт. |
| `commandant.occ.search` | Поиск жильца | Жашоочуну издөө |
| `commandant.occ.searchHint` | ФИО, табельный номер или комната | Аты-жөнү, табель номери же бөлмө |
| `commandant.occ.title` | Заселённость корпусов | Корпустардын толуулугу |
| `commandant.reason.female_floor_full` | Женский этаж заполнен | Аялдар кабаты толду |
| `commandant.reason.new_employee` | Новый сотрудник | Жаңы кызматкер |
| `commandant.reason.overflow` | Переполнение корпуса | Корпус толуп кетти |
| `commandant.reason.repair` | Ремонт комнаты | Бөлмө ремонттоодо |
| `commandant.refresh` | Обновить | Жаңыртуу |
| `commandant.req.assignee` | Исполнитель | Аткаруучу |
| `commandant.req.assigneeHint` | Кто выполнит работу. Поле обязательно. | Ишти ким аткарат. Милдеттүү талаа. |
| `commandant.req.assigneeLabel` | Исполнитель | Аткаруучу |
| `commandant.req.author` | Кто подал | Ким берди |
| `commandant.req.busy` | Выполняется | Аткарылууда |
| `commandant.req.cancel` | Отмена | Жокко чыгаруу |
| `commandant.req.category` | Категория | Категория |
| `commandant.req.comment` | Комментарий | Комментарий |
| `commandant.req.commentHint` | Причина отказа, её увидит автор заявки. Поле обязательно. | Баш тартуунун себеби, аны арыз ээси көрөт. Милдеттүү талаа. |
| `commandant.req.commentLabel` | Комментарий | Комментарий |
| `commandant.req.confirmReject` | Отклонить заявку | Арызды четке кагуу |
| `commandant.req.confirmTake` | Взять в работу | Ишке алуу |
| `commandant.req.created` | Подана | Берилген |
| `commandant.req.done.done` | Заявка № {id} отмечена выполненной. | № {id} арыз аткарылды деп белгиленди. |
| `commandant.req.done.reject` | Заявка № {id} отклонена. | № {id} арыз четке кагылды. |
| `commandant.req.done.take` | Заявка № {id} взята в работу. | № {id} арыз ишке алынды. |
| `commandant.req.empty` | Заявок пока нет | Азырынча арыз жок |
| `commandant.req.emptyFilter` | По выбранным фильтрам заявок нет | Тандалган чыпкалар боюнча арыз жок |
| `commandant.req.emptyFilterHint` | Смените статус или срочность. | Статусту же шашылыштыкты өзгөртүңүз. |
| `commandant.req.emptyHint` | Когда жильцы подадут заявки, они появятся здесь, срочные сверху. | Жашоочулар арыз бергенде, алар ушул жерде чыгат, шашылыштары үстүндө. |
| `commandant.req.filter.all` | Все | Баары |
| `commandant.req.filter.done` | Выполнены | Аткарылган |
| `commandant.req.filter.in_progress` | В работе | Иште |
| `commandant.req.filter.new` | Новые | Жаңы |
| `commandant.req.filter.rejected` | Отклонены | Четке кагылган |
| `commandant.req.finish` | Выполнено | Аткарылды |
| `commandant.req.history` | История статусов | Статустардын тарыхы |
| `commandant.req.number` | Номер | Номери |
| `commandant.req.reject` | Отклонить | Четке кагуу |
| `commandant.req.room` | Комната | Бөлмө |
| `commandant.req.status.done` | Выполнена | Аткарылды |
| `commandant.req.status.in_progress` | В работе | Иште |
| `commandant.req.status.new` | Новая | Жаңы |
| `commandant.req.status.rejected` | Отклонена | Четке кагылды |
| `commandant.req.statusFilter` | Фильтр по статусу | Статус боюнча чыпка |
| `commandant.req.take` | Взять в работу | Ишке алуу |
| `commandant.req.title` | Заявки на обслуживание | Тейлөө арыздары |
| `commandant.req.urgency.all` | Любая срочность | Каалаган шашылыштык |
| `commandant.req.urgency.urgent` | Срочные | Шашылыш |
| `commandant.req.urgencyFilter` | Фильтр по срочности | Шашылыштык боюнча чыпка |
| `commandant.req.urgentBadge` | Авария | Авария |
| `commandant.reset.after` | После сброса вернутся исходные данные демо. Действие нельзя отменить. | Баштапкы абалга келтиргенден кийин демонун баштапкы маалыматы кайтарылат. Аракетти кайтарууга болбойт. |
| `commandant.reset.busy` | Идёт сброс | Аткарылууда |
| `commandant.reset.button` | Сбросить демо | Демону баштапкы абалга келтирүү |
| `commandant.reset.cancel` | Отмена | Жокко чыгаруу |
| `commandant.reset.confirm` | Сбросить | Баштапкы абалга келтирүү |
| `commandant.reset.done` | Демо сброшено: исходные данные восстановлены, загруженные списки, размещения и заявки удалены. | Демо баштапкы абалга келтирилди: баштапкы маалымат калыбына келди, жүктөлгөн тизмелер, жайгаштыруулар жана арыздар өчүрүлдү. |
| `commandant.reset.item1` | загруженные списки на вахту; | жүктөлгөн вахта тизмелери; |
| `commandant.reset.item2` | все размещения и подтверждения; | бардык жайгаштыруулар жана бекитүүлөр; |
| `commandant.reset.item3` | заявки на обслуживание и уведомления. | тейлөө арыздары жана билдирмелер. |
| `commandant.reset.lead` | Будет удалено: | Төмөнкүлөр өчүрүлөт: |
| `commandant.reset.title` | Сбросить демо-данные | Демо маалыматты баштапкы абалга келтирүү |
| `commandant.shift.day` | Дневная | Күндүзгү |
| `commandant.shift.night` | Ночная | Түнкү |
| `commandant.state.day` | Занята, дневная смена | Ээленген, күндүзгү смена |
| `commandant.state.free` | Свободна | Бош |
| `commandant.state.night` | Занята, ночная смена | Ээленген, түнкү смена |
| `commandant.state.occupied` | Занята, смена не указана | Ээленген, смена көрсөтүлгөн эмес |
| `commandant.state.pending` | Ожидает подтверждения | Бекитүүнү күтүүдө |
| `commandant.state.repair` | Ремонт | Ремонт |
| `commandant.tab.approvals` | Подтверждения | Бекитүүлөр |
| `commandant.tab.approvals.short` | Решения | Чечим |
| `commandant.tab.chess` | Шахматка | Төшөк схемасы |
| `commandant.tab.chess.short` | Шахматка | Схема |
| `commandant.tab.occupancy` | Заселённость | Толуулук |
| `commandant.tab.occupancy.short` | Корпуса | Корпус |
| `commandant.tab.requests` | Заявки | Арыздар |
| `commandant.tab.requests.short` | Заявки | Арыздар |
| `commandant.tab.upload` | Загрузка списка | Тизмени жүктөө |
| `commandant.tab.upload.short` | Список | Тизме |
| `commandant.type.needs_approval` | Резерв, нужно подтверждение | Резерв, бекитүү керек |
| `commandant.type.permanent` | Постоянное | Туруктуу |
| `commandant.type.temporary` | Временное | Убактылуу |
| `commandant.unplaced.last` | Последняя загрузка: файл {file}. Список обновляется после каждой загрузки. | Акыркы жүктөө: {file} файлы. Тизме ар бир жүктөөдөн кийин жаңыланат. |
| `commandant.unplaced.none` | Все сотрудники из списка размещены | Тизмедеги бардык кызматкерлер жайгаштырылды |
| `commandant.unplaced.title` | Не хватило мест | Орун жетишпеди |
| `commandant.upload.busy` | Идёт расселение | Жайгаштыруу жүрүүдө |
| `commandant.upload.demoNote` | Для повторного показа можно вернуть исходные данные демо. | Кайра көрсөтүү үчүн демонун баштапкы маалыматын кайтарса болот. |
| `commandant.upload.hint` | Файл Excel отдела кадров с листами «Заезд» и «Выезд». Расселение выполняется сразу после загрузки. | Кадрлар бөлүмүнүн «Заезд» жана «Выезд» барактары бар Excel файлы. Жайгаштыруу жүктөлгөндөн кийин дароо аткарылат. |
| `commandant.upload.noFile` | Файл не выбран | Файл тандалган жок |
| `commandant.upload.noStays` | В этом прогоне нет размещений | Бул прогондо жайгаштыруу жок |
| `commandant.upload.pick` | Выбрать файл Excel | Excel файлын тандоо |
| `commandant.upload.processing` | Файл обрабатывается, подождите | Файл иштетилүүдө, күтө туруңуз |
| `commandant.upload.resultLast` | Последняя загрузка: файл {file}, прогон № {run}. | Акыркы жүктөө: {file} файлы, прогон № {run}. |
| `commandant.upload.resultNew` | Файл {file}: заезд {arrivals}, выезд {departures}. Прогон № {run}. | {file} файлы: келүү {arrivals}, кетүү {departures}. Прогон № {run}. |
| `commandant.upload.stays` | Размещения | Жайгаштыруулар |
| `commandant.upload.submit` | Загрузить и расселить | Жүктөп, жайгаштыруу |
| `commandant.upload.title` | Загрузка списка на вахту | Вахтага тизмени жүктөө |
| `error.ALREADY_UPLOADED` | Этот список уже загружен | Бул тизме мурда эле жүктөлгөн |
| `error.BAD_CATEGORY` | Неизвестная категория заявки | Өтүнмөнүн категориясы белгисиз |
| `error.BAD_STATUS` | Неизвестный статус заявки | Өтүнмөнүн статусу белгисиз |
| `error.BAD_TRANSITION` | Для заявки нельзя выполнить это действие в её текущем статусе | Өтүнмөнүн учурдагы статусунда бул аракетти аткаруу мүмкүн эмес |
| `error.BAD_URGENCY` | Неизвестная срочность заявки | Өтүнмөнүн шашылыштыгы белгисиз |
| `error.EMPTY_DESCRIPTION` | Опишите проблему | Көйгөйдү сүрөттөп жазыңыз |
| `error.FOREIGN_CAMP` | Нет доступа к данным другого лагеря | Башка лагердин маалыматтарына кирүүгө уруксат жок |
| `error.NOT_FOUND` | Запись не найдена | Жазуу табылган жок |
| `error.NO_ACTIVE_STAY` | У вас нет активного проживания: заявку можно подать только из своей комнаты | Сизде активдүү жашоо жок: өтүнмөнү өз бөлмөңүздөн гана бере аласыз |
| `error.NO_BED_IN_CAMP` | В лагере нет свободных коек на эту смену | Лагерде бул смена үчүн бош керебет жок |
| `error.already_booked` | Вы уже записаны на это занятие | Сиз бул сабакка жазылып калгансыз |
| `error.booking_not_found` | Запись не найдена | Жазуу табылган жок |
| `error.employee_not_found` | Сотрудник не найден | Кызматкер табылган жок |
| `error.empty_description` | Опишите проблему | Көйгөйдү сүрөттөп жазыңыз |
| `error.female_floor_full` | Женский этаж заполнен | Аялдар кабаты толук |
| `error.female_floor_full_p4` | Женский этаж заполнен, резерв корпуса П4 исчерпан | Аялдар кабаты толук, П4 корпусунун резерви түгөндү |
| `error.file_invalid` | Файл не удалось прочитать | Файлды окуу мүмкүн болгон жок |
| `error.file_required` | Выберите файл со списком | Тизме файлын тандаңыз |
| `error.forbidden_camp` | Нет доступа к данным другого лагеря | Башка лагердин маалыматтарына кирүүгө укук жок |
| `error.http.401` | Сессия истекла или данные входа неверны | Сессия токтоду же кирүү маалыматтары туура эмес |
| `error.http.403` | Недостаточно прав для этого действия | Бул аракет үчүн укук жетишсиз |
| `error.http.404` | Запись не найдена | Жазуу табылган жок |
| `error.http.422` | Некорректные данные запроса | Суроонун маалыматтары туура эмес |
| `error.http.500` | Внутренняя ошибка сервера | Сервердин ички катасы |
| `error.http.other` | Ошибка запроса ({status}) | Суроо катасы ({status}) |
| `error.invalid_category` | Неизвестная категория заявки | Өтүнмөнүн категориясы белгисиз |
| `error.invalid_credentials` | Неверный табельный номер или PIN | Табелдик номер же PIN туура эмес |
| `error.needs_approval_p1` | Размещение требует подтверждения коменданта | Жайгаштыруу коменданттын ырастоосун талап кылат |
| `error.network` | Нет связи с сервером. Проверьте подключение к сети лагеря | Сервер менен байланыш жок. Лагердин тармагына туташууну текшериңиз |
| `error.no_shift_list` | Списки на вахту ещё не загружались | Вахтанын тизмеси али жүктөлө элек |
| `error.overflow_p4` | Корпус переполнен, сотрудник размещён в резерве П4 | Корпус толуп кетти, кызматкер П4 резервине жайгаштырылды |
| `error.request_bad_status` | Для заявки нельзя выполнить это действие в текущем статусе | Өтүнмөнүн учурдагы статусунда бул аракетти аткарууга болбойт |
| `error.request_forbidden` | Заявка относится к другому лагерю | Өтүнмө башка лагерге тиешелүү |
| `error.request_no_room` | За сотрудником не закреплена комната | Кызматкерге бөлмө бекитилген эмес |
| `error.request_not_found` | Заявка не найдена | Өтүнмө табылган жок |
| `error.role_required` | Недостаточно прав для этого действия | Бул аракет үчүн укук жетишсиз |
| `error.run_not_found` | Прогон расселения не найден | Жайгаштыруу жүгүртүлүшү табылган жок |
| `error.session_full` | Нет свободных мест на это занятие | Бул сабакта бош орун жок |
| `error.session_not_found` | Занятие не найдено | Сабак табылган жок |
| `error.session_other_camp` | Занятие проводится в другом лагере | Сабак башка лагерде өтөт |
| `error.stay_not_found` | Запись о проживании не найдена | Жашоо жөнүндө жазуу табылган жок |
| `error.unknown` | Неизвестная ошибка | Белгисиз ката |
| `error.user_not_found` | Пользователь не найден | Колдонуучу табылган жок |
| `error.wrong_weekday` | Дата не соответствует дню недели этого занятия | Дата бул сабактын жума күнүнө дал келбейт |
| `foreman.camp` | Лагерь | Лагерь |
| `foreman.emptyText` | Вход выполнен успешно. Рабочие экраны подготовлены для вахтовика, коменданта, руководителя и инструктора спортивного зала. Для мастера смены они появятся в следующей версии. | Тутумга кирүү ийгиликтүү аткарылды. Жумушчу экрандар вахтачы, комендант, жетекчи жана спорт залынын инструктору үчүн даярдалган. Смена устасы үчүн алар кийинки версияда пайда болот. |
| `foreman.emptyTitle` | Отдельных экранов для этой роли в прототипе нет | Прототипте бул роль үчүн өзүнчө экрандар жок |
| `foreman.fio` | ФИО | Аты-жөнү |
| `foreman.role` | Роль | Ролу |
| `foreman.tabno` | Табельный номер | Табелдик номер |
| `foreman.title` | Кабинет мастера смены | Смена устатынын кабинети |
| `instructor.absent` | Не пришёл | Келген жок |
| `instructor.attendance` | Посещаемость | Катышуу |
| `instructor.attendanceCaption` | Пришло {came}, не пришло {absent}, не отмечено {unmarked} | Келди {came}, келген жок {absent}, белгиленген жок {unmarked} |
| `instructor.attendanceValue` | {came} из {total} | {total} ичинен {came} |
| `instructor.booked` | Записано {booked} из {capacity} | Жазылгандар {booked} / {capacity} |
| `instructor.came` | Пришёл | Келди |
| `instructor.loadError` | Не удалось загрузить занятия | Сабактарды жүктөө мүмкүн болгон жок |
| `instructor.nav` | Занятия | Сабактар |
| `instructor.noSessions.text` | В вашем лагере на сегодня занятия не запланированы. | Сиздин лагерде бүгүнкү күнгө сабактар пландаштырылган эмес. |
| `instructor.noSessions.title` | Занятий на сегодня нет | Бүгүн сабак жок |
| `instructor.roster` | Записавшиеся | Жазылгандар |
| `instructor.rosterEmpty.text` | На это занятие пока нет записей. | Бул сабакка азырынча жазылгандар жок. |
| `instructor.rosterEmpty.title` | Никто не записан | Эч ким жазылган эмес |
| `instructor.rosterError` | Не удалось загрузить список записавшихся | Жазылгандардын тизмесин жүктөө мүмкүн болгон жок |
| `instructor.rosterFor` | {name}, {time} | {name}, {time} |
| `instructor.tabno` | Таб. № {tabno} | Таб. № {tabno} |
| `instructor.today` | Занятия на сегодня | Бүгүнкү сабактар |
| `instructor.type.Свободное посещение` | Свободное посещение | Эркин катышуу |
| `instructor.type.Секция` | Секция | Секция |
| `instructor.unmarked` | Не отмечен | Белгиленген жок |
| `lang.label` | Язык | Тил |
| `login.busy` | Проверяем | Текшерилүүдө |
| `login.pin` | PIN | PIN |
| `login.required` | Введите табельный номер и PIN | Табелдик номерди жана PIN киргизиңиз |
| `login.submit` | Войти | Кирүү |
| `login.tabno` | Табельный номер | Табелдик номер |
| `login.title` | Вход в систему вахтовых лагерей | Вахта лагерлеринин тутумуна кирүү |
| `manager.kpi.free` | Свободно | Бош |
| `manager.kpi.occupied` | Занято | Ээленген |
| `manager.kpi.total` | Мест всего | Бардыгы орун |
| `manager.note` | Сводка по обоим лагерям. Строку корпуса можно раскрыть до списка жильцов. | Эки лагер боюнча жыйынтык. Корпустун саптарын жашоочулардын тизмесине чейин ачса болот. |
| `manager.tab.chess` | Шахматка | Төшөк схемасы |
| `manager.tab.overview` | Заселённость | Толуулук |
| `manager.title` | Заселённость лагерей | Лагерлердин толуулугу |
| `nav.sections` | Разделы | Бөлүмдөр |
| `notification.request_done` | Заявка №{id} выполнена | №{id} арыз аткарылды |
| `notification.request_in_progress` | Заявка №{id} взята в работу | №{id} арыз иштетилүүдө |
| `notification.request_rejected` | Заявка №{id} отклонена | №{id} арыз четке кагылды |
| `role.commandant` | Комендант | Комендант |
| `role.foreman` | Мастер смены | Смена устаты |
| `role.instructor` | Инструктор | Инструктор |
| `role.manager` | Руководитель | Жетекчи |
| `role.worker` | Вахтовик | Вахтачы |
| `shell.bothCamps` | Оба лагеря | Эки лагерь |
| `shell.logout` | Выйти | Чыгуу |
| `state.errorTitle` | Не удалось загрузить данные | Маалыматты жүктөө мүмкүн болгон жок |
| `state.loading` | Загрузка | Жүктөлүүдө |
| `state.retry` | Повторить | Кайталоо |
| `table.empty` | Нет данных | Маалымат жок |
| `ui.scrollHint` | Прокрутите таблицу вправо | Таблицаны оңго жылдырыңыз |
| `worker.bell.close` | Закрыть | Жабуу |
| `worker.bell.new` | Новое | Жаңы |
| `worker.bell.none` | Уведомлений нет | Билдирүү жок |
| `worker.bell.noneText` | Когда статус заявки изменится, сообщение появится здесь. | Арыздын статусу өзгөргөндө билдирүү ушул жерде пайда болот. |
| `worker.bell.read` | Прочитано | Окулду |
| `worker.bell.readAll` | Прочитать все | Баары окулду |
| `worker.bell.title` | Уведомления | Билдирүүлөр |
| `worker.bell.unread` | Непрочитанных: {n} | Окула элек: {n} |
| `worker.cat.door_lock` | Дверь и замок | Эшик жана кулпу |
| `worker.cat.electricity` | Электричество | Электр |
| `worker.cat.furniture` | Мебель | Эмерек |
| `worker.cat.heating` | Отопление | Жылытуу |
| `worker.cat.other` | Другое | Башка |
| `worker.cat.plumbing` | Сантехника и горячая вода | Сантехника жана ысык суу |
| `worker.home.bed` | Койка | Керебет |
| `worker.home.camp` | Лагерь | Лагерь |
| `worker.home.checkIn` | Заезд | Келүү |
| `worker.home.checkOut` | Выезд | Чыгуу |
| `worker.home.corpus` | Корпус | Корпус |
| `worker.home.noStay` | Размещение ещё не назначено. Место в лагере появится здесь после подтверждения комендантом. | Жайгашуу дагы дайындала элек. Лагердеги орун комендант ырастагандан кийин ушул жерде көрүнөт. |
| `worker.home.position` | Должность | Кызмат орду |
| `worker.home.room` | Комната | Бөлмө |
| `worker.home.shift` | Смена | Алмашуу |
| `worker.home.stay` | Проживание | Жайгашуу |
| `worker.home.title` | Моя вахта | Менин вахтам |
| `worker.loading` | Загрузка… | Жүктөлүүдө… |
| `worker.nav.home` | Моя вахта | Менин вахтам |
| `worker.nav.requests` | Заявки | Арыздар |
| `worker.nav.sport` | Спорт | Спорт |
| `worker.notSet` | Не указано | Көрсөтүлгөн эмес |
| `worker.req.assignee` | Исполнитель: {name} | Аткаруучу: {name} |
| `worker.req.category` | Категория | Категория |
| `worker.req.categoryError` | Выберите категорию | Категорияны тандаңыз |
| `worker.req.descError` | Опишите проблему | Көйгөйдү сүрөттөңүз |
| `worker.req.description` | Описание | Сүрөттөмө |
| `worker.req.empty` | Заявок пока нет | Азырынча арыз жок |
| `worker.req.emptyText` | Отправленные заявки появятся здесь вместе со статусом. | Жөнөтүлгөн арыздар статусу менен бирге ушул жерде көрүнөт. |
| `worker.req.history` | История статусов | Статустар тарыхы |
| `worker.req.mine` | Мои заявки | Менин арыздарым |
| `worker.req.new` | Новая заявка | Жаңы арыз |
| `worker.req.noRoom` | Комната не назначена | Бөлмө дайындала элек |
| `worker.req.noRoomText` | Заявка привязана к комнате, поэтому отправить её можно после подтверждения размещения комендантом. | Арыз бөлмөгө байланыштуу, ошондуктан комендант жайгашууну ырастагандан кийин жөнөтө аласыз. |
| `worker.req.number` | Заявка №{id} | №{id} арыз |
| `worker.req.placeholder` | Что случилось и где именно | Эмне болду жана так кайсы жерде |
| `worker.req.rejectReason` | Причина отказа: {text} | Четке кагуу себеби: {text} |
| `worker.req.room` | Комната | Бөлмө |
| `worker.req.roomValue` | Комната {room}, корпус {corpus} | Бөлмө {room}, корпус {corpus} |
| `worker.req.sending` | Отправка… | Жөнөтүлүүдө… |
| `worker.req.sent` | Заявка №{id} принята. Статус можно отслеживать в списке ниже. | №{id} арыз кабыл алынды. Статусун төмөнкү тизмеден көрсөңүз болот. |
| `worker.req.submit` | Отправить заявку | Арыз жөнөтүү |
| `worker.req.urgent` | Срочно | Шашылыш |
| `worker.req.urgentHint` | Включайте только при аварии: нет воды, электричества или отопления. | Авария болгондо гана иштетиңиз: суу, электр же жылытуу жок болгондо. |
| `worker.retry` | Повторить | Кайталоо |
| `worker.sport.book` | Записаться | Жазылуу |
| `worker.sport.booking` | Запись… | Жазылууда… |
| `worker.sport.cancel` | Отменить | Жокко чыгаруу |
| `worker.sport.cancelling` | Отмена… | Жокко чыгарылууда… |
| `worker.sport.free` | Свободно {free} из {cap} | Бош: {free} / {cap} |
| `worker.sport.full` | Мест нет | Орун жок |
| `worker.sport.mine` | Мои записи | Менин жазылууларым |
| `worker.sport.noBookings` | Активных записей нет. Выберите занятие в расписании ниже. | Активдүү жазылуу жок. Төмөнкү расписаниеден сабакты тандаңыз. |
| `worker.sport.noSchedule` | В расписании на ближайшую неделю занятий нет. | Жакынкы жумада сабактар жок. |
| `worker.sport.schedule` | Расписание на 7 дней | 7 күндүк расписание |
| `worker.sport.status.записан` | Записан | Жазылган |
| `worker.sport.title` | Спорт | Спорт |
| `worker.sport.type.Свободное посещение` | Свободное посещение | Эркин катышуу |
| `worker.sport.type.Секция` | Секция | Секция |
| `worker.status.done` | Выполнена | Аткарылды |
| `worker.status.in_progress` | В работе | Иште |
| `worker.status.new` | Новая | Жаңы |
| `worker.status.rejected` | Отклонена | Четке кагылды |
