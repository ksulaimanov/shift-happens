export const TYPE_LABEL: Record<string, string> = {
  permanent: 'Постоянное',
  temporary: 'Временное',
  needs_approval: 'Резерв, нужно подтверждение',
}

export const REASON_LABEL: Record<string, string> = {
  repair: 'Ремонт комнаты',
  new_employee: 'Новый сотрудник',
  overflow: 'Переполнение корпуса',
  female_floor_full: 'Женский этаж заполнен',
}

export const typeText = (type: string, reason: string | null) =>
  [TYPE_LABEL[type] ?? type, reason ? REASON_LABEL[reason] ?? reason : null].filter(Boolean).join(': ')
