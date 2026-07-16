#!/usr/bin/env python3
"""Argo CD Sync Window의 sync 허용/차단 판정을 로컬에서 재현한다.

클러스터도 Argo CD도 없이, "이 시각에 sync가 허용되는가"만 계산한다.
각 프로젝트의 windows는 같은 디렉터리의 *.yaml에 있는 spec.syncWindows를 그대로 옮긴 것이다.
duration은 yaml의 6h/8h/9h 를 분(minute)으로 환산했다.
"""
from datetime import datetime, timedelta

# deny-window.yaml / allow-window.yaml / precedence.yaml 의 syncWindows를 옮긴 표.
PROJECTS = {
    "deny-window (team-shop)": [
        {"kind": "deny",  "schedule": "0 18 * * 5", "duration": 360, "manualSync": False},  # 금 18:00~24:00
        {"kind": "deny",  "schedule": "0 22 * * *", "duration": 480, "manualSync": True},   # 매일 22:00~06:00
    ],
    "allow-window (team-core)": [
        {"kind": "allow", "schedule": "0 9 * * 1-5", "duration": 540, "manualSync": False}, # 평일 09:00~18:00
    ],
    "precedence (team-batch)": [
        {"kind": "allow", "schedule": "0 0 * * *", "duration": 1440, "manualSync": False},  # 종일 allow
        {"kind": "deny",  "schedule": "0 2 * * *", "duration": 120,  "manualSync": False},  # 매일 02:00~04:00
    ],
}


def parse_field(spec, lo, hi):
    """cron 필드 하나를 매칭되는 정수 집합으로 편다. *, a, a-b, a,b, */n 지원."""
    out = set()
    for part in spec.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/")
            step = int(s)
        if part == "*":
            start, end = lo, hi
        elif "-" in part:
            start, end = (int(x) for x in part.split("-"))
        else:
            start = end = int(part)
        out.update(range(start, end + 1, step))
    return out


def cron_matches(schedule, t):
    """cron 스케줄이 시각 t(분 단위)에 트리거되는가."""
    minute, hour, dom, month, dow = schedule.split()
    if t.minute not in parse_field(minute, 0, 59):
        return False
    if t.hour not in parse_field(hour, 0, 23):
        return False
    if t.day not in parse_field(dom, 1, 31):
        return False
    if t.month not in parse_field(month, 1, 12):
        return False
    cron_dow = (t.weekday() + 1) % 7   # cron: 0=일 .. 6=토, python: 월=0 .. 일=6
    dowset = parse_field(dow, 0, 7)
    if 7 in dowset:                    # cron에서 7과 0은 모두 일요일
        dowset.add(0)
    return cron_dow in dowset


def window_active(w, t):
    """window가 시각 t에 열려 있는가. schedule이 t 이전 duration분 안에 트리거됐으면 열림."""
    base = t.replace(second=0, microsecond=0)
    for k in range(w["duration"]):     # 창은 [start, start+duration) 동안 열림
        if cron_matches(w["schedule"], base - timedelta(minutes=k)):
            return True
    return False


def can_sync(windows, t, is_manual):
    """Argo CD CanSync 로직: deny 우선 → active allow → allow 화이트리스트 밖 차단."""
    active_deny = [w for w in windows if w["kind"] == "deny" and window_active(w, t)]
    active_allow = [w for w in windows if w["kind"] == "allow" and window_active(w, t)]

    if active_deny:
        # deny가 하나라도 걸리면 차단. 단, 수동 sync이고 걸린 deny가 모두 manualSync면 허용.
        manual_ok = all(w["manualSync"] for w in active_deny)
        return is_manual and manual_ok
    if active_allow:
        return True
    # active allow가 없다. allow window가 정의돼 있으면 지금은 화이트리스트 밖 → 차단.
    defined_allow = [w for w in windows if w["kind"] == "allow"]
    if defined_allow:
        manual_ok = all(w["manualSync"] for w in defined_allow)
        return is_manual and manual_ok
    # 창이 없거나 deny window만 있고 지금 열린 게 없다 → 허용.
    return True


def active_label(windows, t):
    labels = []
    for w in windows:
        if window_active(w, t):
            labels.append(f'{w["kind"]}({w["schedule"]})')
    return ", ".join(labels) if labels else "-"


# (시각, 설명) 시나리오. 2026-07-16은 목요일, 07-17은 금요일, 07-18은 토요일.
SCENARIOS = {
    "deny-window (team-shop)": [
        ("2026-07-17 15:00", "금 오후"),
        ("2026-07-17 20:00", "금 저녁"),
        ("2026-07-16 23:00", "목 밤(점검)"),
    ],
    "allow-window (team-core)": [
        ("2026-07-17 11:00", "금 업무중"),
        ("2026-07-17 20:00", "금 저녁"),
        ("2026-07-18 11:00", "토 낮"),
    ],
    "precedence (team-batch)": [
        ("2026-07-17 12:00", "낮"),
        ("2026-07-17 03:00", "새벽 정비"),
    ],
}


def main():
    for project, windows in PROJECTS.items():
        print(f"[{project}]")
        for ts, note in SCENARIOS[project]:
            t = datetime.strptime(ts, "%Y-%m-%d %H:%M")
            active = active_label(windows, t)
            for is_manual in (False, True):
                mode = "manual" if is_manual else "auto  "
                verdict = "허용" if can_sync(windows, t, is_manual) else "차단"
                print(f"  {ts} {note:<10} {mode}  active: {active:<22} → {verdict}")
        print()


if __name__ == "__main__":
    main()
