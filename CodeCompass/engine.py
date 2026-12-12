import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import pandas as pd

TOPICS = {
    'Arrays': [],
    'Sorting': ['Arrays'],
    'Binary Search': ['Sorting'],
    'Recursion': [],
    'Memoization': ['Recursion'],
    'Dynamic Programming': ['Memoization'],
    'Graphs': ['Arrays'],
    'Shortest Paths': ['Graphs'],
}
COLUMNS = ['date', 'topic', 'difficulty', 'minutes', 'retries', 'outcome']
MISTAKE_TYPES = ['none', 'WA', 'TLE', 'MLE', 'RE', 'logic', 'unknown']
_MISTAKE_LOOKUP = {m.lower(): m for m in MISTAKE_TYPES}

_CF_TAG_MAP = {
    'dp': 'Dynamic Programming',
    'shortest paths': 'Shortest Paths',
    'graphs': 'Graphs',
    'dfs and similar': 'Graphs',
    'trees': 'Graphs',
    'binary search': 'Binary Search',
    'sortings': 'Sorting',
    'divide and conquer': 'Recursion',
    'combinatorics': 'Memoization',
    'arrays': 'Arrays',
    'implementation': 'Arrays',
    'brute force': 'Arrays',
}

_CF_VERDICT_MAP = {
    'WRONG_ANSWER': 'WA',
    'TIME_LIMIT_EXCEEDED': 'TLE',
    'MEMORY_LIMIT_EXCEEDED': 'MLE',
    'RUNTIME_ERROR': 'RE',
}

CURATED_PROBLEMS = {
    'Arrays': [
        {'title': 'Watermelon (4A)', 'rating': 800, 'url': 'https://codeforces.com/problemset/problem/4/A'},
        {'title': 'Team (231A)', 'rating': 800, 'url': 'https://codeforces.com/problemset/problem/231/A'},
        {'title': 'Maximum Subarray / Flipping Game (327A)', 'rating': 1200, 'url': 'https://codeforces.com/problemset/problem/327/A'},
    ],
    'Sorting': [
        {'title': 'Twins (160A)', 'rating': 900, 'url': 'https://codeforces.com/problemset/problem/160/A'},
        {'title': 'Dragons (230A)', 'rating': 1000, 'url': 'https://codeforces.com/problemset/problem/230/A'},
        {'title': 'Vanya and Lanterns (492B)', 'rating': 1200, 'url': 'https://codeforces.com/problemset/problem/492/B'},
    ],
    'Binary Search': [
        {'title': 'Interesting drink (706B)', 'rating': 1100, 'url': 'https://codeforces.com/problemset/problem/706/B'},
        {'title': 'Worms (474B)', 'rating': 1200, 'url': 'https://codeforces.com/problemset/problem/474/B'},
        {'title': 'K-th Not Divisible by n (1352C)', 'rating': 1200, 'url': 'https://codeforces.com/problemset/problem/1352/C'},
    ],
    'Recursion': [
        {'title': 'Sum of Digits (102B)', 'rating': 1000, 'url': 'https://codeforces.com/problemset/problem/102/B'},
        {'title': 'Stone Game / Dreamoon and WiFi (476B)', 'rating': 1300, 'url': 'https://codeforces.com/problemset/problem/476/B'},
        {'title': 'Creative Snap (1111C)', 'rating': 1600, 'url': 'https://codeforces.com/problemset/problem/1111/C'},
    ],
    'Memoization': [
        {'title': 'Cut Ribbon (189A)', 'rating': 1300, 'url': 'https://codeforces.com/problemset/problem/189/A'},
        {'title': 'Boredom (455A)', 'rating': 1500, 'url': 'https://codeforces.com/problemset/problem/455/A'},
        {'title': 'Flowers (474D)', 'rating': 1700, 'url': 'https://codeforces.com/problemset/problem/474/D'},
    ],
    'Dynamic Programming': [
        {'title': 'Hit the Lottery (996A)', 'rating': 800, 'url': 'https://codeforces.com/problemset/problem/996/A'},
        {'title': 'Fence (363B)', 'rating': 1100, 'url': 'https://codeforces.com/problemset/problem/363/B'},
        {'title': 'Vacations (698A)', 'rating': 1500, 'url': 'https://codeforces.com/problemset/problem/698/A'},
    ],
    'Graphs': [
        {'title': 'New Year Transportation (500A)', 'rating': 1000, 'url': 'https://codeforces.com/problemset/problem/500/A'},
        {'title': 'Party (115A)', 'rating': 900, 'url': 'https://codeforces.com/problemset/problem/115/A'},
        {'title': 'Kefa and Park (580C)', 'rating': 1500, 'url': 'https://codeforces.com/problemset/problem/580/C'},
    ],
    'Shortest Paths': [
        {'title': 'King Path / Two Buttons (520B)', 'rating': 1400, 'url': 'https://codeforces.com/problemset/problem/520/B'},
        {'title': 'Dijkstra? (20C)', 'rating': 1900, 'url': 'https://codeforces.com/problemset/problem/20/C'},
        {'title': 'Greg and Graph (295B)', 'rating': 1700, 'url': 'https://codeforces.com/problemset/problem/295/B'},
    ],
}


def validate(df):
    """Validate and normalize historical practice data."""
    if not set(COLUMNS).issubset(df.columns):
        raise ValueError('Missing required CSV columns')
    cols = COLUMNS + (['mistake_type'] if 'mistake_type' in df.columns else [])
    df = df[cols].copy()
    if 'mistake_type' not in df.columns:
        df['mistake_type'] = 'none'
    else:
        df['mistake_type'] = (
            df['mistake_type']
            .fillna('none')
            .astype(str)
            .str.strip()
            .str.lower()
            .map(_MISTAKE_LOOKUP)
        )
    df['date'] = pd.to_datetime(df.date, errors='raise')
    if getattr(df['date'].dt, 'tz', None) is not None:
        df['date'] = df['date'].dt.tz_localize(None)
    for c in ['difficulty', 'minutes', 'retries']:
        df[c] = pd.to_numeric(df[c], errors='raise')
    if (
        df.empty
        or df.isna().any().any()
        or not df.topic.isin(TOPICS).all()
        or not df.outcome.isin(['solved', 'failed', 'abandoned']).all()
        or not df.difficulty.between(800, 3500).all()
        or (df[['minutes', 'retries']] < 0).any().any()
    ):
        raise ValueError('Invalid or empty practice data')
    return df.sort_values('date')


def metrics(df):
    """Compute per-topic mastery, attempt stats, and dominant mistake type."""
    rows = []
    for topic in TOPICS:
        g = df[df.topic == topic].tail(10)
        if g.empty:
            rows.append([topic, 0, None, None, None, None, None, None, None])
            continue
        success = (g.outcome == 'solved').mean()
        abandon = (g.outcome == 'abandoned').mean()
        retry = g.retries.mean()
        minutes = g.minutes.mean()
        difficulty = g.difficulty.mean()
        # Transparent heuristic, not a validated assessment.
        score = 100 * (
            0.65 * success
            + 0.15 * (1 - abandon)
            + 0.10 / (1 + retry)
            + 0.10 * min(1, 30 / max(1, minutes))
        )
        mistakes = g.loc[g.mistake_type != 'none', 'mistake_type']
        top_mistake = mistakes.mode().iloc[0] if not mistakes.empty else '—'
        rows.append([
            topic,
            len(g),
            round(score, 1),
            round(100 * success, 1),
            round(minutes, 1),
            round(retry, 1),
            round(100 * abandon, 1),
            round(difficulty),
            top_mistake,
        ])
    return pd.DataFrame(
        rows,
        columns=[
            'Topic',
            'Attempts',
            'Mastery',
            'Success %',
            'Avg minutes',
            'Avg retries',
            'Abandoned %',
            'Avg difficulty',
            'Top mistake',
        ],
    ).set_index('Topic')


def _recommended_rating(n, score, avg_diff):
    """Adapt recommended practice rating based on evidence and mastery."""
    if n == 0:
        return 800
    base = int(round(avg_diff / 100) * 100)
    if n < 3:
        return max(800, min(3500, base))
    if score < 50:
        offset = -200
    elif score < 65:
        offset = -100
    else:
        offset = 0
    return max(800, min(3500, base + offset))


def recommend_problems(topic, target_rating, limit=3):
    """Return curated practice problems sorted by proximity to target_rating."""
    items = CURATED_PROBLEMS.get(topic, [])
    return sorted(items, key=lambda p: abs(p['rating'] - target_rating))[:limit]


def roadmap(m):
    """Build an ordered learning roadmap placing weak prerequisites first."""
    result = []
    seen = set()

    def visit(t, target):
        for p in TOPICS[t]:
            visit(p, target)
        score = m.loc[t, 'Mastery']
        n = m.loc[t, 'Attempts']
        if t not in seen and (n < 3 or score < 75):
            seen.add(t)
            reason = 'Insufficient evidence' if n < 3 else f'Mastery {score:.0f}/100'
            if t != target:
                reason += f'; prerequisite for {target}'
            difficulty = _recommended_rating(n, score, m.loc[t, 'Avg difficulty'])
            result.append({
                'Topic': t,
                'Why': reason,
                'Practice rating': difficulty,
                'Top mistake': m.loc[t, 'Top mistake'],
                'Problems': recommend_problems(t, difficulty, limit=2),
            })

    weak = m.sort_values('Mastery', na_position='last')
    for t in weak.index:
        visit(t, t)
    return result


def generate_study_plan(roadmap_items, daily_minutes=60, days=7):
    """Allocate a structured multi-day study schedule from the roadmap."""
    if not roadmap_items or days <= 0:
        return []
    problems_per_day = max(1, round(daily_minutes / 25))
    plan = []
    for day_idx in range(days):
        stage = roadmap_items[day_idx % len(roadmap_items)]
        plan.append({
            'Day': f'Day {day_idx + 1}',
            'Topic': stage['Topic'],
            'Target Rating': stage['Practice rating'],
            'Problems': problems_per_day,
            'Est. Minutes': daily_minutes,
            'Focus': stage['Why'],
            'Mistake Check': stage.get('Top mistake', '—'),
            'Suggested Problems': stage.get('Problems', []),
        })
    return plan


def study_plan_markdown(plan):
    """Render a generated study plan as downloadable Markdown."""
    lines = ['# CodeCompass Personalised Study Plan\n']
    for item in plan:
        lines.append(
            f"## {item['Day']}: {item['Topic']} (Rating ~{item['Target Rating']})"
        )
        lines.append(
            f"- **Target:** {item['Problems']} problems (~{item['Est. Minutes']} min)"
        )
        lines.append(f"- **Reason:** {item['Focus']}")
        if item['Mistake Check'] and item['Mistake Check'] != '—':
            lines.append(f"- **Mistake Watch:** {item['Mistake Check']}")
        if item['Suggested Problems']:
            probs = ', '.join(
                f"[{p['title']} ({p['rating']})]({p['url']})"
                for p in item['Suggested Problems']
            )
            lines.append(f"- **Practice Problems:** {probs}")
        lines.append('')
    return '\n'.join(lines)


def evaluate_milestones(df, m):
    """Compute concrete learning milestones from practice history and mastery."""
    solved = int((df.outcome == 'solved').sum())
    clean_solves = int(((df.outcome == 'solved') & (df.retries == 0)).sum())
    mastered = int(((m['Mastery'].fillna(0) >= 75) & (m['Attempts'] >= 3)).sum())
    active_days = int(df['date'].dt.normalize().nunique())
    foundations = all(
        (m.loc[t, 'Attempts'] >= 3 and (m.loc[t, 'Mastery'] or 0) >= 75)
        for t in ('Arrays', 'Sorting')
    )
    return [
        {
            'title': 'First 10 Solves',
            'progress': f'{min(solved, 10)}/10 solved',
            'achieved': solved >= 10,
        },
        {
            'title': 'Clean Solve',
            'progress': f'{clean_solves} zero-retry solves',
            'achieved': clean_solves >= 1,
        },
        {
            'title': 'Foundations Solid',
            'progress': 'Arrays & Sorting ≥75 mastery',
            'achieved': foundations,
        },
        {
            'title': 'Halfway Mastered',
            'progress': f'{mastered}/{len(TOPICS)} topics mastered',
            'achieved': mastered >= len(TOPICS) // 2,
        },
        {
            'title': 'Consistent Cadence',
            'progress': f'{active_days}/5 active study days',
            'achieved': active_days >= 5,
        },
    ]


def progress_over_time(df):
    """Compute daily and cumulative success rate progression over time."""
    if df.empty:
        return pd.DataFrame(columns=['Daily Success %', 'Cumulative Success %'])
    ordered = df.sort_values('date').copy()
    ordered['day'] = ordered['date'].dt.normalize()
    ordered['solved'] = (ordered['outcome'] == 'solved').astype(float)
    daily = ordered.groupby('day')['solved'].agg(['sum', 'count'])
    daily['Daily Success %'] = (100 * daily['sum'] / daily['count']).round(1)
    daily['Cumulative Success %'] = (
        100 * daily['sum'].cumsum() / daily['count'].cumsum()
    ).round(1)
    return daily[['Daily Success %', 'Cumulative Success %']]


def _map_cf_topic(tags):
    """Map Codeforces problem tags to the first matching tracked topic."""
    for tag in tags:
        mapped = _CF_TAG_MAP.get(tag.lower())
        if mapped:
            return mapped
    return None


def fetch_codeforces_history(handle, count=100):
    """Fetch and normalize public Codeforces submissions for a handle."""
    clean_handle = handle.strip()
    if not clean_handle:
        raise ValueError('Please enter a valid Codeforces handle.')
    url = (
        'https://codeforces.com/api/user.status?'
        + urllib.parse.urlencode({'handle': clean_handle, 'from': 1, 'count': count})
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        try:
            err_body = json.loads(exc.read().decode('utf-8'))
            msg = err_body.get('comment', f'HTTP {exc.code}: {exc.reason}')
        except Exception:
            msg = f'HTTP {exc.code}: {exc.reason}'
        raise RuntimeError(msg) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        reason = getattr(exc, 'reason', str(exc))
        raise RuntimeError(f'Network error contacting Codeforces API: {reason}') from exc

    if payload.get('status') != 'OK':
        raise RuntimeError(payload.get('comment', 'Codeforces API returned an error.'))

    grouped = {}
    for sub in payload.get('result', []):
        prob = sub.get('problem', {})
        topic = _map_cf_topic(prob.get('tags', []))
        rating = prob.get('rating')
        if not topic or not rating or not (800 <= rating <= 3500):
            continue
        key = (prob.get('contestId', 0), prob.get('index', ''), prob.get('name', ''))
        grouped.setdefault(key, {'topic': topic, 'rating': rating, 'subs': []})
        grouped[key]['subs'].append(sub)

    rows = []
    for entry in grouped.values():
        subs = sorted(entry['subs'], key=lambda s: s.get('creationTimeSeconds', 0))
        solved = any(s.get('verdict') == 'OK' for s in subs)
        non_ok = [s for s in subs if s.get('verdict') != 'OK']
        retries = len(non_ok) if not solved else next(
            (idx for idx, s in enumerate(subs) if s.get('verdict') == 'OK'), 0
        )
        last_ts = subs[-1].get('creationTimeSeconds', 0)
        first_ts = subs[0].get('creationTimeSeconds', last_ts)
        est_minutes = max(10, min(120, round((last_ts - first_ts) / 60) or 25))
        outcome = 'solved' if solved else 'failed'
        last_verdict = non_ok[-1].get('verdict', '') if non_ok else ''
        mistake = 'none' if (solved and retries == 0) else _CF_VERDICT_MAP.get(last_verdict, 'unknown')
        dt = datetime.fromtimestamp(last_ts, tz=timezone.utc).replace(tzinfo=None)
        rows.append([
            dt.strftime('%Y-%m-%d %H:%M:%S'),
            entry['topic'],
            int(entry['rating']),
            int(est_minutes),
            int(retries),
            outcome,
            mistake,
        ])

    if not rows:
        raise ValueError(
            f'No rated submissions matching tracked topics were found for "{clean_handle}".'
        )
    return validate(pd.DataFrame(rows, columns=COLUMNS + ['mistake_type']))
