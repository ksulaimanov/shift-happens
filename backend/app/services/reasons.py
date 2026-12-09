"""Машинные коды причин расселения для интерфейса.

allocation.py собирает причину готовой русской строкой, а интерфейс на другом
языке должен её перевести. Здесь строка разбирается обратно в код и параметры;
сама строка (поле reason) остаётся как есть и служит запасным вариантом.
Новый шаблон в allocation.py без правила здесь даёт reason_code = None, это
ловит tests/test_reasons.py на всех волнах кейса.
"""

from __future__ import annotations

import json
import re

_SHIFT = {"дневной": "Дневная", "ночной": "Ночная"}
_CAMP = {"Пионерском лагере": "Пионерский лагерь", "Лагере 2700": "Лагерь 2700"}

# Префиксы составной причины: allocation._explain_choice(prefix=...)
_PREFIXES = [
    (re.compile(r"^новый сотрудник, подселён к коллегам по подразделению и должности$"), "new_colleagues"),
    (re.compile(r"^новый сотрудник, свободных коллегских комнат нет, временно в П4$"), "new_p4"),
    (re.compile(r"^в профильном корпусе (?P<pref>.+) нет мест, временно в П4$"), "overflow_p4"),
    (re.compile(r"^свободных мест нет ни в корпусе (?P<pref>.+), ни в П4, предложен П1$"), "needs_p1"),
]
_CORPUS = re.compile(r"^корпус (?P<corpus>\S+) соответствует подразделению «(?P<department>.+)»$")
_COLLEAGUES = "в комнате уже живут коллеги того же подразделения и смены"
_FILLED = re.compile(r"^комната не пустая \(занято мест: (?P<filled>\d+)\)$")
_FREE = "свободная койка, подходящая по лагерю, полу и смене"

# Целые строки
_WHOLE = [
    (re.compile(r"^закреплённая койка (?P<bed>\S+)$"), "home_bed"),
    (re.compile(r"^ранее закреплённое временное место (?P<bed>\S+)$"), "pinned_bed"),
    (re.compile(r"^комната (?P<room>\S+) на ремонте, временно в П4 до возвращения на (?P<bed>\S+)$"), "repair_p4"),
    (re.compile(r"^комната на ремонте, альтернативная временная койка (?P<bed>\S+) в П4$"), "repair_alt_p4"),
    (re.compile(r"^женский этаж П3 полон, временно комната (?P<room>\S+) в П4 "), "female_p4"),
    (re.compile(r"^Комната (?P<room>\S+) снова в работе — можно вернуть .+ с (?P<from_bed>\S+) на закреплённую койку (?P<bed>\S+)\.$"), "return_home"),
]

# «Не хватило мест»: короткая причина (Unplaced.reason) и сообщение руководителю (Notification.message)
_UNPLACED = [
    (re.compile(r"нет свободных мест для (?P<shift>дневной|ночной) смены в (?P<camp>Пионерском лагере|Лагере 2700)"), "no_bed_shift"),
    (re.compile(r"В (?P<camp>Лагере 2700) нет свободных мест для (?P<shift>дневной|ночной) смены"), "no_bed_shift"),
    (re.compile(r"женском этаже П3 и (?:пустых комнат в П4|в резерве П4)"), "no_bed_female"),
    (re.compile(r"ни у коллег, ни в резервном корпусе П4"), "no_bed_new"),
    (re.compile(r"(?:С|с)вободных мест не осталось ни в корпусе (?P<pref>.+?), ни в резерве \(П4, П1\)"), "no_bed_reserve"),
    (re.compile(r"^комната (?P<room>\S+) на ремонте, в резервном корпусе П4 свободных мест нет$"), "repair_no_p4"),
    (re.compile(r"^комната на ремонте, в резервном корпусе П4 свободных мест больше нет$"), "repair_no_p4_more"),
]


def _fields(code: str | None, params: dict | None = None) -> dict:
    return {"reason_code": code, "reason_params": params or {}}


def _params(m: re.Match) -> dict:
    p = dict(m.groupdict())
    if "shift" in p:
        p["shift"] = _SHIFT[p["shift"]]
    if "camp" in p:
        p["camp"] = _CAMP.get(p["camp"], p["camp"])
    return p


def assignment_reason(reason: str | None) -> dict:
    """{reason_code, reason_params} для причины размещения (Stay.reason / Assignment.reason)."""
    if not reason:
        return _fields(None)
    for rx, code in _WHOLE:
        m = rx.search(reason)
        if m:
            return _fields(code, _params(m))

    parts = reason.split("; ")
    code = "choice"
    params: dict = {}
    for rx, c in _PREFIXES:
        m = rx.match(parts[0])
        if m:
            code, params = c, _params(m)
            parts = parts[1:]
            break
    params.update({"colleagues": False})
    recognized = code != "choice"
    for part in parts:
        if m := _CORPUS.match(part):
            params.update(m.groupdict()); recognized = True
        elif part == _COLLEAGUES:
            params["colleagues"] = True; recognized = True
        elif m := _FILLED.match(part):
            params["filled"] = int(m["filled"]); recognized = True
        elif part == _FREE:
            recognized = True
        else:
            return _fields(None)
    return _fields(code, params) if recognized else _fields(None)


def unplaced_reason(text: str | None) -> dict:
    """{reason_code, reason_params} для «не хватило мест»."""
    for rx, code in _UNPLACED:
        m = rx.search(text or "")
        if m:
            return _fields(code, _params(m))
    return _fields(None)


def worker_notification(kind: str, payload: str | None) -> dict:
    """Коды уведомлений вахтовика; параметры берутся из payload."""
    try:
        data = json.loads(payload) if payload else {}
    except ValueError:
        data = {}
    if kind == "stay_approved":
        return _fields("stay_approved", {"bed_code": data.get("bed_code")})
    if kind == "stay_rejected":
        return _fields("stay_rejected_new_bed", {"bed_code": data["bed_code"]}) if data.get("bed_code") else _fields("stay_rejected_no_bed")
    if kind == "request_status_changed":
        return _fields("request_status_changed", {"request_id": data.get("request_id"), "status": data.get("status")})
    if kind in ("room_repair", "room_returned"):
        return _fields(kind, {"room_number": data.get("room_number"), "bed_code": data.get("bed_code")})
    if kind == "booking_cancelled":
        return _fields("booking_cancelled")
    return _fields(None)
