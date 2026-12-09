import type { Dict } from '../../i18n'

// Строки роли «мастер смены»: ключи с префиксом foreman.*
export const ru: Dict = {
  'foreman.tab.brigade': 'Бригада',
  'foreman.tab.handover': 'Пересменка',
  'foreman.tab.requests': 'Заявки',

  'foreman.badge.notArrived': 'Не прибыл',

  // Бригада
  'foreman.brigade.title': 'Бригада',
  'foreman.brigade.note': 'Сотрудники вашего подразделения и смены, которые сегодня на вахте.',
  'foreman.brigade.kpi.onSite': 'На вахте',
  'foreman.brigade.kpi.arriving': 'Заезжают',
  'foreman.brigade.kpi.pending': 'Ждут подтверждения',
  'foreman.brigade.kpi.unplaced': 'Не хватило мест',
  'foreman.brigade.search': 'Поиск по бригаде',
  'foreman.brigade.searchHint': 'ФИО, табельный номер или комната',
  'foreman.brigade.room': 'Корпус {corpus}, {room}, койка {bed}',
  'foreman.brigade.checkOut': 'Выезд {date}',
  'foreman.brigade.empty': 'На вахте никого нет',
  'foreman.brigade.emptyHint': 'В вашем подразделении и смене сейчас нет проживающих сотрудников.',
  'foreman.brigade.noMatches': 'Никого не нашли',
  'foreman.brigade.noMatchesHint': 'Проверьте ФИО, табельный номер или номер комнаты.',

  // Пересменка
  'foreman.handover.title': 'Пересменка',
  'foreman.handover.note': 'Заезды и выезды бригады на ближайшие 7 дней.',
  'foreman.handover.placed': 'Размещён',
  'foreman.handover.pending': 'Ждёт подтверждения',
  'foreman.handover.unplaced': 'Не размещён',
  'foreman.handover.arrived': 'Прибыл',
  'foreman.handover.notArrived': 'Не прибыл',
  'foreman.handover.marking': 'Отмечаем…',
  'foreman.handover.leaving': 'Выезд: корпус {corpus}, {room}, койка {bed}',
  'foreman.handover.undated': 'Без известной даты заезда',
  'foreman.handover.empty': 'На ближайшие 7 дней заездов и выездов нет',
  'foreman.handover.emptyHint': 'Список обновится, когда появятся новые заезды или выезды бригады.',

  // Заявки
  'foreman.req.title': 'Заявки по комнатам бригады',
  'foreman.req.note': 'Заявки по комнатам, где сегодня живёт кто-то из бригады, включая старые заявки других жильцов.',
  'foreman.req.room': 'Комната {room}',
  'foreman.req.empty': 'Заявок пока нет',
  'foreman.req.emptyHint': 'Заявки по комнатам бригады появятся здесь вместе со статусом.',
  'foreman.req.fileFor': 'Подать заявку за сотрудника',
  'foreman.req.employee': 'Сотрудник',
  'foreman.req.employeePlaceholder': 'Выберите сотрудника бригады',
  'foreman.req.employeeError': 'Выберите сотрудника',
  'foreman.req.submit': 'Отправить заявку',
}

export const ky: Dict = {
  'foreman.tab.brigade': 'Бригада',
  'foreman.tab.handover': 'Смена алышуу',
  'foreman.tab.requests': 'Арыздар',

  'foreman.badge.notArrived': 'Келбеди',

  // Бригада
  'foreman.brigade.title': 'Бригада',
  'foreman.brigade.note': 'Бүгүн вахтада турган өз бөлүмүңүздүн жана смена кызматкерлери.',
  'foreman.brigade.kpi.onSite': 'Вахтада',
  'foreman.brigade.kpi.arriving': 'Келе жатат',
  'foreman.brigade.kpi.pending': 'Ырастоону күтөт',
  'foreman.brigade.kpi.unplaced': 'Орун жетишпеди',
  'foreman.brigade.search': 'Бригада боюнча издөө',
  'foreman.brigade.searchHint': 'Аты-жөнү, табелдик номер же бөлмө',
  'foreman.brigade.room': '{corpus} корпусу, {room}, {bed} керебети',
  'foreman.brigade.checkOut': 'Чыгуу {date}',
  'foreman.brigade.empty': 'Вахтада эч ким жок',
  'foreman.brigade.emptyHint': 'Сиздин бөлүмүңүздө жана сменаңызда учурда жашаган кызматкер жок.',
  'foreman.brigade.noMatches': 'Эч ким табылган жок',
  'foreman.brigade.noMatchesHint': 'Аты-жөнүн, табелдик номерин же бөлмөнүн номерин текшериңиз.',

  // Пересменка
  'foreman.handover.title': 'Смена алышуу',
  'foreman.handover.note': 'Жакынкы 7 күнгө бригаданын келүүлөрү жана кетүүлөрү.',
  'foreman.handover.placed': 'Жайгаштырылды',
  'foreman.handover.pending': 'Ырастоону күтөт',
  'foreman.handover.unplaced': 'Жайгаштырылган эмес',
  'foreman.handover.arrived': 'Келди',
  'foreman.handover.notArrived': 'Келбеди',
  'foreman.handover.marking': 'Белгиленүүдө…',
  'foreman.handover.leaving': 'Чыгуу: {corpus} корпусу, {room}, {bed} керебети',
  'foreman.handover.undated': 'Келүү датасы белгисиз',
  'foreman.handover.empty': 'Жакынкы 7 күнгө келүү-кетүү жок',
  'foreman.handover.emptyHint': 'Бригаданын жаңы келүүлөрү же кетүүлөрү пайда болгондо тизме жаңырат.',

  // Заявки
  'foreman.req.title': 'Бригаданын бөлмөлөрү боюнча арыздар',
  'foreman.req.note': 'Бүгүн бригададан бирөө жашаган бөлмөлөр боюнча арыздар, башка жашоочулардын эски арыздарын кошо.',
  'foreman.req.room': '{room} бөлмөсү',
  'foreman.req.empty': 'Азырынча арыз жок',
  'foreman.req.emptyHint': 'Бригаданын бөлмөлөрү боюнча арыздар статусу менен бирге ушул жерде көрүнөт.',
  'foreman.req.fileFor': 'Кызматкер үчүн арыз берүү',
  'foreman.req.employee': 'Кызматкер',
  'foreman.req.employeePlaceholder': 'Бригададан кызматкерди тандаңыз',
  'foreman.req.employeeError': 'Кызматкерди тандаңыз',
  'foreman.req.submit': 'Арызды жөнөтүү',
}
