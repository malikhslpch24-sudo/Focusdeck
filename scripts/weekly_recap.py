#!/usr/bin/env python3
"""FocusDeck v3.0 — Bilan hebdomadaire Discord (stdlib uniquement)."""
import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    PARIS_TZ = ZoneInfo("Europe/Paris")
except Exception:
    PARIS_TZ = timezone(timedelta(hours=1))

USER_AGENT = "FocusDeck-WeeklyRecap/1.0"
XP_PER_LEVEL = 250


def fetch_gist_data(gist_id, token, filename):
    url = f"https://api.github.com/gists/{gist_id}"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    })
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    files = payload.get("files", {})
    target = filename if filename and filename in files else next(iter(files))
    content = files[target]["content"]

    return json.loads(content)


def compute_streak(daily, today):
    def active(d):
        return bool(d and (d.get("minutes", 0) > 0 or d.get("xp", 0) > 0 or d.get("tasksDone", 0) > 0 or d.get("challenges", 0) > 0))
    cur = today
    if not active(daily.get(cur.strftime("%Y-%m-%d"))):
        cur -= timedelta(days=1)
    streak = 0
    while active(daily.get(cur.strftime("%Y-%m-%d"))):
        streak += 1
        cur -= timedelta(days=1)
    return streak


def build_embed(data):
    now = datetime.now(PARIS_TZ).date()
    keys7 = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    daily = data.get("daily", {})
    xp = int(data.get("xp", 0))
    level = 1 + xp // XP_PER_LEVEL
    mins7 = sum(daily.get(k, {}).get("minutes", 0) for k in keys7)
    tasks7 = sum(daily.get(k, {}).get("tasksDone", 0) for k in keys7)
    ch7 = sum(daily.get(k, {}).get("challenges", 0) for k in keys7)
    streak = compute_streak(daily, now)
    tags = {}
    for s in data.get("sessions", []):
        if s.get("date") in keys7:
            t = s.get("tag") or "Focus"
            tags[t] = tags.get(t, 0) + int(s.get("minutes", 0))
    top_tag = max(tags.items(), key=lambda kv: kv[1]) if tags else None
    top_str = f"{top_tag[0]} ({top_tag[1]} min)" if top_tag else "Aucune"
    best_math = data.get("challenges", {}).get("bestMathScore", 0)
    day_names = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    max_min = max(25, max(daily.get(k, {}).get("minutes", 0) for k in keys7))
    lines = []
    for k in keys7:
        d_obj = datetime.strptime(k, "%Y-%m-%d").date()
        m = daily.get(k, {}).get("minutes", 0)
        filled = round((m / max_min) * 10)
        bar = "\u2588" * filled + "\u2591" * (10 - filled)
        lines.append(f"{day_names[d_obj.weekday()]}  {bar}  {m:3d}m")
    return {
        "embeds": [{
            "title": "Bilan FocusDeck de la semaine",
            "color": 0x3FB950,
            "description": "```\n" + "\n".join(lines) + "\n```",
            "fields": [
                {"name": "Focus", "value": f"{mins7} min", "inline": True},
                {"name": "XP & Niveau", "value": f"LVL {level} ({xp} XP)", "inline": True},
                {"name": "Taches", "value": f"{tasks7} terminee(s)", "inline": True},
                {"name": "Serie", "value": f"{streak} jour(s)", "inline": True},
                {"name": "Categorie principale", "value": top_str, "inline": True},
                {"name": "Pause defi", "value": f"{ch7} partie(s) | rec {best_math}", "inline": True},
            ],
            "footer": {"text": "FocusDeck v3.0 - GitHub Actions"},
        }]
    }


def post_discord(webhook_url, payload):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(webhook_url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    })
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status not in (200, 204):
            raise RuntimeError(f"Discord HTTP {resp.status}")


def main():
    gist_id = os.environ["GIST_ID"]
    gist_token = os.environ["GIST_TOKEN"]
    filename = os.environ.get("GIST_FILENAME", "focusdeck-data.json")
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "")
    dry_run = os.environ.get("DRY_RUN", "0") == "1"
    data = fetch_gist_data(gist_id, gist_token, filename)
    embed = build_embed(data)
    if dry_run or not webhook:
        print(json.dumps(embed, indent=2, ensure_ascii=False))
        return
    post_discord(webhook, embed)
    print("Bilan envoye sur Discord avec succes.")


if __name__ == "__main__":
    main()
