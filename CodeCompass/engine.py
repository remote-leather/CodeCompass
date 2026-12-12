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
            })

    weak = m.sort_values('Mastery', na_position='last')
    for t in weak.index:
        visit(t, t)
    return result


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
