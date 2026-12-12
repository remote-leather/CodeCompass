import html
import io
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from engine import (
    COLUMNS,
    MISTAKE_TYPES,
    TOPICS,
    fetch_codeforces_history,
    generate_study_plan,
    metrics,
    progress_over_time,
    roadmap,
    study_plan_markdown,
    validate,
)

st.set_page_config(
    page_title='CodeCompass | Competitive Programming Analytics & Study Planner',
    page_icon='🧭',
    layout='wide',
    initial_sidebar_state='expanded',
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2.5rem;
    }
    .header-shell {
        background: linear-gradient(120deg, #0f172a 0%, #1e293b 65%, #0f3d7a 100%);
        border: 1px solid rgba(148, 163, 184, 0.24);
        border-radius: 14px;
        padding: 1.25rem 1.6rem;
        margin-bottom: 1.15rem;
        color: #f8fafc;
    }
    .header-title {
        font-size: 1.65rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        margin: 0 0 0.25rem 0;
        color: #ffffff;
    }
    .header-sub {
        font-size: 0.94rem;
        color: #cbd5e1;
        margin: 0;
    }
    .pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin-top: 0.75rem;
    }
    .pill {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        background: rgba(255, 255, 255, 0.10);
        color: #e2e8f0;
        border: 1px solid rgba(255, 255, 255, 0.16);
    }
    .spotlight-card {
        background: rgba(37, 99, 235, 0.08);
        border: 1px solid rgba(59, 130, 246, 0.30);
        border-left: 4px solid #2563eb;
        border-radius: 10px;
        padding: 1rem 1.2rem;
        margin-bottom: 1rem;
    }
    .stage-badge {
        display: inline-block;
        padding: 0.16rem 0.55rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        margin-right: 0.4rem;
    }
    .badge-red { background: #fee2e2; color: #991b1b; }
    .badge-amber { background: #fef3c7; color: #92400e; }
    .badge-blue { background: #dbeafe; color: #1e40af; }
    .badge-green { background: #dcfce7; color: #166534; }
    .badge-gray { background: #f1f5f9; color: #475569; }
    .legend-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.55rem;
        margin-bottom: 0.75rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

MISTAKE_TIPS = {
    'WA': 'Verify edge cases, constraints, off-by-one bounds, and 64-bit integer overflow.',
    'TLE': 'Analyze time complexity against input limits before coding; optimize inner loops.',
    'MLE': 'Audit array/table dimensions and recursion depth; reuse memory where possible.',
    'RE': 'Guard against out-of-bounds indexing, division by zero, and stack overflow.',
    'logic': 'Dry-run your algorithm on small counterexamples before implementing.',
    'unknown': 'Review failed submissions and tag the root cause to sharpen recommendations.',
}

TEMPLATE_CSV = (
    'date,topic,difficulty,minutes,retries,outcome,mistake_type\n'
    '2026-11-01,Arrays,1000,20,0,solved,none\n'
    '2026-11-02,Recursion,1300,45,2,failed,WA\n'
)

# Sidebar: Fast Data Import
st.sidebar.markdown('### ⚡ Quick Import')
with st.sidebar.expander('Import from Codeforces Handle', expanded=False):
    cf_handle = st.text_input('Codeforces handle', placeholder='e.g. tourist')
    cf_count = st.slider('Recent submissions to scan', 20, 200, 100, 20)
    if st.button('Fetch Submissions', width='stretch', type='primary'):
        try:
            with st.spinner(f'Fetching {cf_handle} from Codeforces...'):
                cf_df = fetch_codeforces_history(cf_handle, count=cf_count)
            st.session_state.data = cf_df
            st.session_state.source = f'cf:{cf_handle.strip()}'
            st.session_state.source_label = f'Codeforces: {cf_handle.strip()}'
            st.toast(f'Imported {len(cf_df)} problems for {cf_handle.strip()}', icon='✅')
        except Exception as exc:
            st.error(str(exc))

upload = st.sidebar.file_uploader('Upload practice history (CSV)', type='csv')
st.sidebar.download_button(
    '📄 Download CSV Template',
    TEMPLATE_CSV,
    'codecompass_template.csv',
    'text/csv',
    width='stretch',
)

default_bytes = (Path(__file__).parent / 'sample.csv').read_bytes()
if upload is not None:
    source_key = upload.getvalue()
    if st.session_state.get('last_upload_key') != source_key:
        try:
            st.session_state.data = validate(pd.read_csv(io.BytesIO(source_key)))
            st.session_state.source = source_key
            st.session_state.last_upload_key = source_key
            st.session_state.source_label = f'Uploaded: {upload.name}'
        except Exception as exc:
            st.error(f'Could not load CSV: {exc}')
            st.stop()
elif 'data' not in st.session_state:
    st.session_state.data = validate(pd.read_csv(io.BytesIO(default_bytes)))
    st.session_state.source = 'sample'
    st.session_state.source_label = 'Synthetic Demo Dataset'

source_label = st.session_state.get('source_label', 'Synthetic Demo Dataset')
st.sidebar.caption(f'Active dataset: **{source_label}**')

if st.session_state.get('source') != 'sample' and upload is None:
    if st.sidebar.button('Reset to Demo Dataset', width='stretch'):
        st.session_state.data = validate(pd.read_csv(io.BytesIO(default_bytes)))
        st.session_state.source = 'sample'
        st.session_state.source_label = 'Synthetic Demo Dataset'
        st.rerun()

# Sidebar: Manual Practice Logger
with st.sidebar.form('practice'):
    st.markdown('### ✍️ Log Practice Attempt')
    topic = st.selectbox('Topic', list(TOPICS))
    difficulty = st.slider('Difficulty rating', 800, 3500, 1200, 100)
    minutes = st.number_input('Time spent (minutes)', 0, 600, 25)
    retries = st.number_input('Wrong submissions / retries', 0, 100, 0)
    outcome = st.selectbox('Outcome', ['solved', 'failed', 'abandoned'])
    mistake_type = st.selectbox('Mistake type', MISTAKE_TYPES)
    if st.form_submit_button('Add Attempt', width='stretch', type='primary'):
        date = max(
            pd.Timestamp.now(),
            st.session_state.data.date.max() + pd.Timedelta(seconds=1),
        )
        new_row = pd.DataFrame(
            [[date, topic, difficulty, minutes, retries, outcome, mistake_type]],
            columns=COLUMNS + ['mistake_type'],
        )
        st.session_state.data = validate(
            pd.concat([st.session_state.data, new_row], ignore_index=True)
        )
        st.toast(f'Logged {outcome} attempt for {topic}', icon='✅')

df = st.session_state.data
m = metrics(df)
path = roadmap(m)

solved_count = int((df.outcome == 'solved').sum())
success_pct = 100 * (df.outcome == 'solved').mean()
mastered_count = int(((m['Mastery'].fillna(0) >= 75) & (m['Attempts'] >= 3)).sum())

st.sidebar.markdown('---')
st.sidebar.download_button(
    '⬇️ Export Updated History (CSV)',
    df.to_csv(index=False),
    'practice.csv',
    'text/csv',
    width='stretch',
)

# Header Banner
st.markdown(
    f"""
    <div class="header-shell">
        <div class="header-title">🧭 CodeCompass — Competitive Programming Analytics &amp; Study Planner</div>
        <p class="header-sub">
            Structured performance diagnostics, prerequisite gap detection, curated practice problems, and adaptive weekly study schedules.
        </p>
        <div class="pill-row">
            <span class="pill">📊 {html.escape(source_label)}</span>
            <span class="pill">🧩 {len(TOPICS)} Tracked Concepts</span>
            <span class="pill">🎯 Mastery Target: 75/100</span>
            <span class="pill">📅 Structured Study Planner</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Top KPI Row
k1, k2, k3, k4 = st.columns(4)
with k1:
    with st.container(border=True):
        st.metric('Total Attempts', len(df), f'{solved_count} solved')
with k2:
    with st.container(border=True):
        st.metric('Success Rate', f'{success_pct:.0f}%', f"{int((df.outcome == 'abandoned').sum())} abandoned")
with k3:
    with st.container(border=True):
        st.metric('Topics Mastered', f'{mastered_count}/{len(TOPICS)}', '≥75 mastery & ≥3 tries')
with k4:
    with st.container(border=True):
        st.metric('Roadmap Stages', len(path), 'All clear!' if not path else f'Next: {path[0]["Topic"]}')

t1, t2, t3, t4, t5 = st.tabs([
    '📊 Overview & Mastery',
    '🗺️ Adaptive Roadmap & Problems',
    '📅 Weekly Study Plan',
    '🕸️ Concept Graph',
    '📈 Progress & History',
])

with t1:
    chart_df = m.reset_index().copy()
    chart_df['Mastery_val'] = chart_df['Mastery'].fillna(0)
    chart_df['Status'] = chart_df.apply(
        lambda r: 'No data'
        if r['Attempts'] == 0
        else ('Mastered (≥75)' if r['Mastery_val'] >= 75 and r['Attempts'] >= 3 else ('Developing (50–74)' if r['Mastery_val'] >= 50 else 'Weak (<50)')),
        axis=1,
    )

    col_left, col_right = st.columns([3, 2], gap='large')
    with col_left:
        st.subheader('Concept Mastery Overview')
        color_scale = alt.Scale(
            domain=['Mastered (≥75)', 'Developing (50–74)', 'Weak (<50)', 'No data'],
            range=['#10b981', '#f59e0b', '#ef4444', '#94a3b8'],
        )
        bars = (
            alt.Chart(chart_df)
            .mark_bar(cornerRadiusEnd=6, height=24)
            .encode(
                x=alt.X('Mastery_val:Q', scale=alt.Scale(domain=[0, 100]), title='Mastery Score (0–100)'),
                y=alt.Y('Topic:N', sort='-x', title=None),
                color=alt.Color('Status:N', scale=color_scale, legend=alt.Legend(orient='bottom', title=None)),
                tooltip=[
                    alt.Tooltip('Topic:N'),
                    alt.Tooltip('Mastery:Q', format='.1f'),
                    alt.Tooltip('Success %:Q', format='.1f'),
                    alt.Tooltip('Attempts:Q'),
                    alt.Tooltip('Avg difficulty:Q', title='Avg Rating'),
                    alt.Tooltip('Top mistake:N'),
                ],
            )
            .properties(height=300)
        )
        threshold = (
            alt.Chart(pd.DataFrame({'x': [75]}))
            .mark_rule(strokeDash=[5, 4], color='#2563eb', strokeWidth=2)
            .encode(x='x:Q')
        )
        st.altair_chart(bars + threshold, width='stretch')

    with col_right:
        st.subheader('Outcome & Mistake Breakdown')
        outcome_counts = df['outcome'].value_counts().rename_axis('Outcome').reset_index(name='Count')
        outcome_chart = (
            alt.Chart(outcome_counts)
            .mark_arc(innerRadius=46, outerRadius=78)
            .encode(
                theta=alt.Theta('Count:Q'),
                color=alt.Color(
                    'Outcome:N',
                    scale=alt.Scale(
                        domain=['solved', 'failed', 'abandoned'],
                        range=['#10b981', '#ef4444', '#f59e0b'],
                    ),
                    legend=alt.Legend(orient='bottom', title=None),
                ),
                tooltip=['Outcome:N', 'Count:Q'],
            )
            .properties(height=180)
        )
        st.altair_chart(outcome_chart, width='stretch')

        mistakes_only = df[df['mistake_type'] != 'none']
        if mistakes_only.empty:
            st.info('No mistake tags recorded yet. Import from Codeforces or tag failed attempts in the sidebar.')
        else:
            m_counts = mistakes_only['mistake_type'].value_counts().rename_axis('Mistake').reset_index(name='Count')
            m_bar = (
                alt.Chart(m_counts)
                .mark_bar(cornerRadiusEnd=5, color='#4f46e5', height=18)
                .encode(
                    x=alt.X('Count:Q', title='Occurrences'),
                    y=alt.Y('Mistake:N', sort='-x', title=None),
                    tooltip=['Mistake:N', 'Count:Q'],
                )
                .properties(height=120)
            )
            st.altair_chart(m_bar, width='stretch')

    st.subheader('Difficulty vs. Time-to-Solve Diagnostics')
    scatter = (
        alt.Chart(df)
        .mark_circle(size=75, opacity=0.78)
        .encode(
            x=alt.X('difficulty:Q', scale=alt.Scale(zero=False), title='Problem Rating'),
            y=alt.Y('minutes:Q', title='Time Spent (min)'),
            color=alt.Color(
                'outcome:N',
                scale=alt.Scale(domain=['solved', 'failed', 'abandoned'], range=['#10b981', '#ef4444', '#f59e0b']),
                legend=alt.Legend(orient='bottom', title=None),
            ),
            tooltip=['topic:N', 'difficulty:Q', 'minutes:Q', 'retries:Q', 'outcome:N', 'mistake_type:N'],
        )
        .properties(height=240)
    )
    st.altair_chart(scatter, width='stretch')

    st.subheader('Detailed Topic Metrics')
    st.dataframe(
        m,
        width='stretch',
        column_config={
            'Mastery': st.column_config.ProgressColumn(
                'Mastery', help='Weighted heuristic over latest 10 attempts', format='%.1f', min_value=0, max_value=100
            ),
            'Success %': st.column_config.ProgressColumn(
                'Success %', format='%.1f%%', min_value=0, max_value=100
            ),
            'Avg difficulty': st.column_config.NumberColumn('Avg Rating', format='%d'),
        },
    )

with t2:
    if not path:
        st.success('🎉 All tracked topics meet the mastery threshold (≥75 with ≥3 attempts)!')
    else:
        top = path[0]
        top_score = m.loc[top['Topic'], 'Mastery']
        score_text = 'No data yet' if pd.isna(top_score) else f'{top_score:.0f}/100'
        mistake_note = (
            f" · <strong>Focus area:</strong> {top['Top mistake']} ({MISTAKE_TIPS.get(top['Top mistake'], '')})"
            if top.get('Top mistake') and top['Top mistake'] != '—'
            else ''
        )
        st.markdown(
            f"""
            <div class="spotlight-card">
                <div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;color:#2563eb;margin-bottom:0.2rem;">
                    ⭐ Priority Next Focus
                </div>
                <div style="font-size:1.2rem;font-weight:700;margin-bottom:0.2rem;">
                    1. {top['Topic']} — Practice around rating {top['Practice rating']}
                </div>
                <div style="font-size:0.9rem;opacity:0.92;">
                    <strong>Why:</strong> {top['Why']} (Current mastery: {score_text}){mistake_note}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.subheader('Personalised Learning Sequence & Curated Practice')
        for i, p in enumerate(path, 1):
            t_name = p['Topic']
            score = m.loc[t_name, 'Mastery']
            attempts = int(m.loc[t_name, 'Attempts'])
            if attempts == 0 or pd.isna(score):
                badge = '<span class="stage-badge badge-gray">Unseen</span>'
                prog_val = 0.0
            elif score < 50:
                badge = f'<span class="stage-badge badge-red">Weak · {score:.0f}/100</span>'
                prog_val = float(score) / 100.0
            else:
                badge = f'<span class="stage-badge badge-amber">Developing · {score:.0f}/100</span>'
                prog_val = float(score) / 100.0

            with st.container(border=True):
                c_info, c_rating = st.columns([4, 1])
                with c_info:
                    st.markdown(f"**Stage {i}: {t_name}** &nbsp; {badge}", unsafe_allow_html=True)
                    details = f"**Reason:** {p['Why']}"
                    if p.get('Top mistake') and p['Top mistake'] != '—':
                        tip = MISTAKE_TIPS.get(p['Top mistake'], '')
                        details += f" &nbsp;|&nbsp; **Top mistake:** `{p['Top mistake']}`"
                        if tip:
                            details += f" — _{tip}_"
                    st.markdown(details)
                    probs = p.get('Problems', [])
                    if probs:
                        links = ' · '.join(f"[{pr['title']} ({pr['rating']})]({pr['url']})" for pr in probs)
                        st.markdown(f"**Recommended Practice:** {links}")
                    st.progress(min(1.0, max(0.0, prog_val)))
                with c_rating:
                    st.metric('Target Rating', p['Practice rating'])

with t3:
    st.subheader('Structured Personalised Study Plan')
    if not path:
        st.success('All tracked topics are mastered! Try raising your target rating or importing more contest history.')
    else:
        p_col1, p_col2, p_col3 = st.columns([2, 2, 2])
        with p_col1:
            daily_mins = st.slider('Daily study time (minutes)', 30, 180, 60, 15)
        with p_col2:
            plan_days = st.slider('Schedule horizon (days)', 3, 14, 7, 1)
        plan = generate_study_plan(path, daily_minutes=daily_mins, days=plan_days)
        with p_col3:
            st.markdown('<div style="height: 1.7rem;"></div>', unsafe_allow_html=True)
            st.download_button(
                '⬇️ Export Study Plan (.md)',
                study_plan_markdown(plan),
                'codecompass_study_plan.md',
                'text/markdown',
                width='stretch',
            )

        for item in plan:
            with st.container(border=True):
                d_left, d_right = st.columns([4, 1])
                with d_left:
                    st.markdown(
                        f"**{item['Day']} — {item['Topic']}** "
                        f"<span class='stage-badge badge-blue'>Rating ~{item['Target Rating']}</span>"
                        f"<span class='stage-badge badge-green'>{item['Problems']} problems · {item['Est. Minutes']} min</span>",
                        unsafe_allow_html=True,
                    )
                    st.caption(f"Focus: {item['Focus']}")
                    if item['Suggested Problems']:
                        links = ' · '.join(
                            f"[{pr['title']} ({pr['rating']})]({pr['url']})"
                            for pr in item['Suggested Problems']
                        )
                        st.markdown(f"**Practice Queue:** {links}")
                with d_right:
                    if item['Mistake Check'] and item['Mistake Check'] != '—':
                        st.metric('Mistake Watch', item['Mistake Check'])
                    else:
                        st.metric('Target Count', f"{item['Problems']} probs")

with t4:
    st.subheader('Concept Prerequisite Dependency Graph')
    st.markdown(
        """
        <div class="legend-row">
            <span class="stage-badge badge-green">● Mastered (≥75)</span>
            <span class="stage-badge badge-amber">● Developing (50–74)</span>
            <span class="stage-badge badge-red">● Weak (&lt;50)</span>
            <span class="stage-badge badge-gray">● No Data</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    dot = (
        'digraph { rankdir=LR; bgcolor="transparent"; '
        'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, penwidth=1.4]; '
        'edge [color="#64748b", penwidth=1.3];'
    )
    for t, ps in TOPICS.items():
        score = m.loc[t, 'Mastery']
        attempts = m.loc[t, 'Attempts']
        if attempts == 0 or pd.isna(score):
            fill, border, label_score = '#e2e8f0', '#94a3b8', 'No data'
        elif score < 50:
            fill, border, label_score = '#fecaca', '#ef4444', f'{score:.0f}/100'
        elif score < 75:
            fill, border, label_score = '#fde68a', '#f59e0b', f'{score:.0f}/100'
        else:
            fill, border, label_score = '#bbf7d0', '#10b981', f'{score:.0f}/100'
        dot += f'"{t}" [label="{t}\\n({label_score})", fillcolor="{fill}", color="{border}"];'
        for p in ps:
            dot += f'"{p}" -> "{t}";'
    st.graphviz_chart(dot + '}', width='stretch')
    st.caption('Arrows point from prerequisite concepts to dependent advanced topics. Weak prerequisites are prioritized in your roadmap and study plan.')

with t5:
    st.subheader('Success Rate Progression Over Time')
    prog = progress_over_time(df).reset_index()
    if not prog.empty:
        prog_melted = prog.melt(id_vars='day', var_name='Metric', value_name='Success %')
        line = (
            alt.Chart(prog_melted)
            .mark_line(point=True, strokeWidth=2.5)
            .encode(
                x=alt.X('day:T', title='Date'),
                y=alt.Y('Success %:Q', scale=alt.Scale(domain=[0, 100]), title='Success Rate (%)'),
                color=alt.Color(
                    'Metric:N',
                    scale=alt.Scale(
                        domain=['Cumulative Success %', 'Daily Success %'],
                        range=['#2563eb', '#10b981'],
                    ),
                    legend=alt.Legend(orient='bottom', title=None),
                ),
                tooltip=[
                    alt.Tooltip('day:T', title='Date'),
                    alt.Tooltip('Metric:N'),
                    alt.Tooltip('Success %:Q', format='.1f'),
                ],
            )
            .properties(height=260)
        )
        st.altair_chart(line, width='stretch')

    st.subheader('Before vs. After Cutoff Comparison')
    cutoff = st.date_input(
        'Compare attempts before and on/after this date',
        df.date.iloc[len(df) // 2].date(),
    )
    before = df[df.date < pd.Timestamp(cutoff)]
    after = df[df.date >= pd.Timestamp(cutoff)]
    comparison = pd.concat(
        [
            metrics(before)['Success %'].rename('Before'),
            metrics(after)['Success %'].rename('After'),
        ],
        axis=1,
    )
    comparison['Change'] = comparison['After'] - comparison['Before']

    comp_plot = (
        comparison[['Before', 'After']]
        .reset_index()
        .melt(id_vars='Topic', var_name='Period', value_name='Success %')
        .dropna()
    )
    if not comp_plot.empty:
        comp_chart = (
            alt.Chart(comp_plot)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X('Topic:N', title=None),
                xOffset='Period:N',
                y=alt.Y('Success %:Q', scale=alt.Scale(domain=[0, 100])),
                color=alt.Color(
                    'Period:N',
                    scale=alt.Scale(domain=['Before', 'After'], range=['#94a3b8', '#2563eb']),
                    legend=alt.Legend(orient='bottom', title=None),
                ),
                tooltip=['Topic:N', 'Period:N', alt.Tooltip('Success %:Q', format='.1f')],
            )
            .properties(height=240)
        )
        st.altair_chart(comp_chart, width='stretch')

    st.dataframe(
        comparison,
        width='stretch',
        column_config={
            'Before': st.column_config.NumberColumn('Before (%)', format='%.1f%%'),
            'After': st.column_config.NumberColumn('After (%)', format='%.1f%%'),
            'Change': st.column_config.NumberColumn('Change', format='%+.1f%%'),
        },
    )

    st.subheader('Attempt History Explorer')
    f1, f2, f3 = st.columns(3)
    with f1:
        sel_topics = st.multiselect('Filter by topic', list(TOPICS), default=list(TOPICS))
    with f2:
        sel_outcomes = st.multiselect('Filter by outcome', ['solved', 'failed', 'abandoned'], default=['solved', 'failed', 'abandoned'])
    with f3:
        sel_mistakes = st.multiselect('Filter by mistake', MISTAKE_TYPES, default=MISTAKE_TYPES)

    filtered = df[
        df['topic'].isin(sel_topics)
        & df['outcome'].isin(sel_outcomes)
        & df['mistake_type'].isin(sel_mistakes)
    ].sort_values('date', ascending=False)
    st.dataframe(filtered, width='stretch', hide_index=True)
