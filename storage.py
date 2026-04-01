import json
import os
from datetime import date, datetime

DATA_FILE = "data/users.json"


def load_users() -> dict:
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_users(users: dict):
    os.makedirs("data", exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def get_user(user_id: int) -> dict | None:
    return load_users().get(str(user_id))


def save_user(user_id: int, data: dict):
    users = load_users()
    users[str(user_id)] = data
    save_users(users)


def delete_user(user_id: int):
    users = load_users()
    if str(user_id) in users:
        del users[str(user_id)]
        save_users(users)


def new_user_profile(goals: list[str], checkin_time: str) -> dict:
    return {
        "goals": goals,
        "checkin_time": checkin_time,
        "streak": 0,
        "total_checkins": 0,
        "missed_days": 0,
        "checkins": [],
        "last_checkin_date": None,
        "created_at": date.today().isoformat(),
    }


def compute_missed_days(last_checkin_date_str: str | None) -> int:
    """Returns how many days the user missed since last check-in (0 or more)."""
    if not last_checkin_date_str:
        return 0
    last = date.fromisoformat(last_checkin_date_str)
    delta = (date.today() - last).days
    return max(0, delta - 1)


def update_streak(profile: dict) -> tuple[dict, int]:
    """
    Updates streak based on today vs last check-in.
    Returns (updated_profile, missed_days).
    """
    today_str = date.today().isoformat()
    last = profile.get("last_checkin_date")

    missed = compute_missed_days(last)

    if last == today_str:
        # Already checked in today — don't update
        return profile, 0

    if last is None:
        profile["streak"] = 1
    else:
        last_date = date.fromisoformat(last)
        delta = (date.today() - last_date).days
        if delta == 1:
            profile["streak"] += 1
        else:
            profile["streak"] = 1
            profile["missed_days"] = profile.get("missed_days", 0) + missed

    profile["total_checkins"] = profile.get("total_checkins", 0) + 1
    profile["last_checkin_date"] = today_str
    return profile, missed


def get_current_personality_index(profile: dict) -> int:
    """Rotates personality every 7 check-ins, cycles through 4 personalities."""
    return (profile.get("total_checkins", 0) // 7) % 4


def get_recent_checkins(profile: dict, n: int = 7) -> list[dict]:
    return profile.get("checkins", [])[-n:]
