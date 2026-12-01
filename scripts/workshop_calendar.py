"""Draw the public GitHub contribution calendar for Saamarth's workshop."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-date") and a.get("data-level") in {"0", "1", "2", "3", "4"}:
            self.days[date.fromisoformat(a["data-date"])] = int(a["data-level"])


def draw(days, end):
    start = end - timedelta(days=181)
    dates = [start + timedelta(days=n) for n in range(182)]
    if any(day not in days for day in dates):
        raise ValueError("Incomplete calendar; keeping the last published graphic")
    active = sum(bool(days[day]) for day in dates)
    counts = Counter(day.strftime("%b %Y") for day in dates if days[day])
    busiest = counts.most_common(1)
    note = f'{busiest[0][0]} · {busiest[0][1]} active days' if busiest else 'No activity in this period'
    colors = ["#323231", "#ff6e54", "#ff927c", "#ffb39f", "#f2f2f0"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 188" role="img">',
             f'<title>{active} active days from {start} to {end}</title>',
             '<style>text{font-family:Consolas,monospace}.label{font-family:Arial,sans-serif;font-weight:700}</style>',
             '<rect x=".5" y=".5" width="799" height="187" fill="#131312" stroke="#424240"/>',
             '<text class="label" x="15" y="27" fill="#f2f2f0" font-size="14">Contribution history</text>',
             f'<text x="785" y="27" text-anchor="end" fill="#cececa" font-size="11">{start:%d %b %Y} – {end:%d %b %Y}</text>']
    for row in range(7):
        for week in range(26):
            level = days[dates[7 * week + row]]
            x, y = 18 + week * 28.6 + row * 3.1, 70 + row * 8
            h = [0, 4, 9, 14, 20][level]
            parts.append(f'<path fill="{colors[level]}" d="M{x:.1f} {y-h}h19l5 -4h-19z"/>')
            if h:
                parts.append(f'<path fill="#ff2600" d="M{x:.1f} {y-h}h19v{h}h-19z"/><path fill="#9d1e0b" d="M{x+19:.1f} {y-h}l5 -4v{h}l-5 4z"/>')
    parts.extend(['<path d="M1 144h798" stroke="#424240"/>',
                  f'<text class="label" x="15" y="170" fill="#ff8e77" font-size="14">{active} active days</text>',
                  f'<text x="785" y="170" text-anchor="end" fill="#cececa" font-size="11">Busiest month · {note}</text></svg>'])
    return ''.join(parts)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--output", type=Path, default=Path("assets/activity.svg"))
    dest = args.parse_args().output
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = end - timedelta(days=181)
    url = f"https://github.com/users/SaamarthS/contributions?from={start}&to={end}"
    req = Request(url, headers={"User-Agent": "SaamarthS-profile-calendar"})
    cal = Calendar()
    with urlopen(req, timeout=30) as response:
        cal.feed(response.read().decode())
    graphic = draw(cal.days, end)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(graphic, encoding="utf-8")
