import datetime
import json
import os
import urllib.request

USERNAME = os.environ.get("LEETCODE_USER", "Kushagra892")


def fetch_calendar(username: str) -> dict:
    # 1. Try alfa-leetcode-api proxy first (reliable on GitHub Actions)
    try:
        url = f"https://alfa-leetcode-api.onrender.com/{username}/calendar"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as res:
            data = json.loads(res.read().decode("utf-8"))
            raw = data.get("submissionCalendar", "{}")
            return json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        pass

    # 2. Fallback to LeetCode GraphQL
    query = {
        "query": """
        query userProfileCalendar($username: String!) {
          matchedUser(username: $username) {
            userCalendar { submissionCalendar }
          }
        }""",
        "variables": {"username": username},
    }
    req = urllib.request.Request(
        "https://leetcode.com/graphql",
        data=json.dumps(query).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Referer": f"https://leetcode.com/u/{username}/",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as res:
        data = json.loads(res.read().decode("utf-8"))
        raw = data["data"]["matchedUser"]["userCalendar"]["submissionCalendar"]
        return json.loads(raw)


def build_grid(cal: dict):
    end_date = datetime.datetime.now(datetime.timezone.utc).date()
    days_since_sunday = (end_date.weekday() + 1) % 7
    start_date = end_date - datetime.timedelta(weeks=52, days=days_since_sunday)

    day_counts = {}
    for ts, cnt in cal.items():
        d = datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc).date()
        day_counts[d] = day_counts.get(d, 0) + int(cnt)

    grid = [[0] * 53 for _ in range(7)]
    targets = []
    cur = start_date
    for col in range(53):
        for row in range(7):
            if cur <= end_date:
                cnt = day_counts.get(cur, 0)
                if cnt > 0:
                    lvl = 1 if cnt == 1 else (2 if cnt <= 3 else (3 if cnt <= 5 else 4))
                    grid[row][col] = lvl
                    targets.append((col, row))
            cur += datetime.timedelta(days=1)

    path = [(0, 0)]
    remaining = set(targets)
    cx, cy = 0, 0
    if not remaining:
        for col in range(1, 53):
            path.append((col, 0))
    else:
        while remaining:
            nxt = min(remaining, key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
            remaining.remove(nxt)
            while cx != nxt[0]:
                cx += 1 if nxt[0] > cx else -1
                path.append((cx, cy))
            while cy != nxt[1]:
                cy += 1 if nxt[1] > cy else -1
                path.append((cx, cy))

    eat_step = {}
    for idx, pos in enumerate(path):
        if pos not in eat_step and grid[pos[1]][pos[0]] > 0:
            eat_step[pos] = idx

    return grid, path, eat_step


def render_svg(grid, path, eat_step, dark=True) -> str:
    colors = (
        ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
        if dark
        else ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
    )
    snake_colors = ["#a855f7", "#9333ea", "#7e22ce", "#6b21a8"]
    cell, gap, pad_x, pad_y = 11, 3, 16, 16
    step_px = cell + gap
    w = pad_x * 2 + 53 * step_px - gap
    h = pad_y * 2 + 7 * step_px - gap + 24
    total_steps = max(len(path) - 1, 1)
    dur = max(8, min(20, round(len(path) * 0.14, 1)))

    css = [
        f".bar{{fill:{colors[2]};transform-box:fill-box;transform-origin:left;animation:prog {dur}s linear infinite}}",
        f"@keyframes prog{{0%{{transform:scaleX(0)}}95%{{transform:scaleX(1)}}100%{{transform:scaleX(1)}}}}",
    ]

    rects = []
    for r in range(7):
        for c in range(53):
            x = pad_x + c * step_px
            y = pad_y + r * step_px
            lvl = grid[r][c]
            fill = colors[lvl]
            if (c, r) in eat_step:
                pct = round((eat_step[(c, r)] / total_steps) * 92, 2)
                p_after = min(pct + 0.5, 99.0)
                cls = f"c{c}_{r}"
                css.append(
                    f".{cls}{{animation:e{c}_{r} {dur}s linear infinite}}"
                    f"@keyframes e{c}_{r}{{0%,{pct}%{{fill:{fill}}}{p_after}%,98%{{fill:{colors[0]}}}100%{{fill:{fill}}}}}"
                )
                rects.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2"/>')
            else:
                rects.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}"/>')

    # Snake segments (head + 3 tail segments)
    snakes = []
    for seg_idx, scolor in enumerate(snake_colors):
        frames = []
        sample_every = max(1, len(path) // 80)
        indices = list(range(0, len(path), sample_every))
        if indices[-1] != len(path) - 1:
            indices.append(len(path) - 1)
        for i in indices:
            pi = max(0, i - seg_idx)
            px, py = path[pi]
            pct = round((i / total_steps) * 92, 2)
            tx = px * step_px
            ty = py * step_px
            frames.append(f"{pct}%{{transform:translate({tx}px,{ty}px)}}")
        last_x, last_y = path[max(0, len(path) - 1 - seg_idx)]
        frames.append(f"100%{{transform:translate({last_x*step_px}px,{last_y*step_px}px)}}")
        css.append(f".s{seg_idx}{{fill:{scolor};animation:sk{seg_idx} {dur}s linear infinite}}")
        css.append(f"@keyframes sk{seg_idx}{{{''.join(frames)}}}")
        sz = cell if seg_idx == 0 else cell - 1
        off = 0 if seg_idx == 0 else 0.5
        snakes.append(
            f'<rect class="s{seg_idx}" x="{pad_x+off}" y="{pad_y+off}" width="{sz}" height="{sz}" rx="3"/>'
        )

    bar_y = pad_y + 7 * step_px + 8
    bar_w = 53 * step_px - gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        f'<style>{"".join(css)}</style>'
        f'{"".join(rects)}'
        f'{"".join(reversed(snakes))}'
        f'<rect x="{pad_x}" y="{bar_y}" width="{bar_w}" height="6" rx="3" fill="{colors[0]}"/>'
        f'<rect class="bar" x="{pad_x}" y="{bar_y}" width="{bar_w}" height="6" rx="3"/>'
        f"</svg>"
    )


def main():
    os.makedirs("dist", exist_ok=True)
    cal = fetch_calendar(USERNAME)
    grid, path, eat_step = build_grid(cal)
    with open("dist/leetcode-contribution-grid-snake-dark.svg", "w", encoding="utf-8") as f:
        f.write(render_svg(grid, path, eat_step, dark=True))
    with open("dist/leetcode-contribution-grid-snake.svg", "w", encoding="utf-8") as f:
        f.write(render_svg(grid, path, eat_step, dark=False))


if __name__ == "__main__":
    main()
