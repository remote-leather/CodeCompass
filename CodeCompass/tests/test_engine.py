import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine


class _MockResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode('utf-8')

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestEngine(unittest.TestCase):
    def test_validate_sample_csv_backward_compatible(self):
        sample_path = Path(__file__).resolve().parents[1] / 'sample.csv'
        df = engine.validate(pd.read_csv(sample_path))
        self.assertEqual(len(df), 64)
        self.assertIn('mistake_type', df.columns)
        self.assertTrue((df['mistake_type'] == 'none').all())

    def test_validate_timezone_aware_dates_normalized(self):
        df = engine.validate(pd.DataFrame([
            ['2026-11-01T10:00:00Z', 'Arrays', 1000, 20, 0, 'solved'],
            ['2026-11-02T12:30:00Z', 'Sorting', 1100, 25, 1, 'failed'],
        ], columns=engine.COLUMNS))
        self.assertIsNone(df['date'].dt.tz)

    def test_validate_rejects_invalid_inputs(self):
        base = pd.DataFrame([['2026-11-01', 'Arrays', 1000, 20, 0, 'solved']], columns=engine.COLUMNS)
        with self.assertRaises(ValueError):
            engine.validate(base.drop(columns=['outcome']))
        with self.assertRaises(ValueError):
            engine.validate(base.iloc[0:0])
        bad_topic = base.copy()
        bad_topic.loc[0, 'topic'] = 'UnknownTopic'
        with self.assertRaises(ValueError):
            engine.validate(bad_topic)
        bad_diff = base.copy()
        bad_diff.loc[0, 'difficulty'] = 4000
        with self.assertRaises(ValueError):
            engine.validate(bad_diff)
        bad_neg = base.copy()
        bad_neg.loc[0, 'minutes'] = -5
        with self.assertRaises(ValueError):
            engine.validate(bad_neg)

    def test_validate_normalizes_mistake_type_and_rejects_invalid(self):
        valid = pd.DataFrame([
            ['2026-11-01', 'Recursion', 1200, 30, 2, 'failed', 'tle'],
            ['2026-11-02', 'Recursion', 1200, 20, 0, 'solved', None],
        ], columns=engine.COLUMNS + ['mistake_type'])
        out = engine.validate(valid)
        self.assertEqual(list(out['mistake_type']), ['TLE', 'none'])

        invalid = valid.copy()
        invalid.loc[0, 'mistake_type'] = 'bogus_error'
        with self.assertRaises(ValueError):
            engine.validate(invalid)

    def test_metrics_and_top_mistake(self):
        df = engine.validate(pd.DataFrame([
            ['2026-11-01', 'Recursion', 1300, 40, 2, 'failed', 'TLE'],
            ['2026-11-02', 'Recursion', 1300, 40, 2, 'failed', 'TLE'],
            ['2026-11-03', 'Recursion', 1300, 35, 1, 'failed', 'WA'],
            ['2026-11-04', 'Recursion', 1300, 20, 0, 'solved', 'none'],
        ], columns=engine.COLUMNS + ['mistake_type']))
        m = engine.metrics(df)
        self.assertEqual(m.loc['Recursion', 'Attempts'], 4)
        self.assertEqual(m.loc['Recursion', 'Top mistake'], 'TLE')
        self.assertEqual(m.loc['Arrays', 'Attempts'], 0)

    def test_roadmap_orders_prerequisites_and_adapts_rating(self):
        rows = []
        for i in range(4):
            rows.append([f'2026-11-0{i+1}', 'Arrays', 1000, 15, 0, 'solved', 'none'])
            rows.append([f'2026-11-0{i+1}', 'Recursion', 1400, 50, 3, 'failed', 'WA'])
            rows.append([f'2026-11-0{i+1}', 'Dynamic Programming', 1600, 50, 3, 'failed', 'TLE'])
        for i in range(2):
            rows.append([f'2026-11-0{i+1}', 'Memoization', 1400, 30, 1, 'solved', 'none'])
        for i in range(2, 4):
            rows.append([f'2026-11-0{i+1}', 'Memoization', 1400, 45, 2, 'failed', 'MLE'])

        df = engine.validate(pd.DataFrame(rows, columns=engine.COLUMNS + ['mistake_type']))
        m = engine.metrics(df)
        rm = engine.roadmap(m)
        topics = [item['Topic'] for item in rm]
        self.assertLess(topics.index('Recursion'), topics.index('Memoization'))
        self.assertLess(topics.index('Memoization'), topics.index('Dynamic Programming'))

        by_topic = {item['Topic']: item for item in rm}
        self.assertEqual(by_topic['Recursion']['Practice rating'], 1200)
        self.assertEqual(by_topic['Memoization']['Practice rating'], 1300)
        self.assertEqual(by_topic['Dynamic Programming']['Practice rating'], 1400)
        self.assertTrue(len(by_topic['Recursion']['Problems']) > 0)

    def test_curated_problems_and_study_plan(self):
        for topic in engine.TOPICS:
            self.assertTrue(len(engine.recommend_problems(topic, 1200)) > 0)

        sample_path = Path(__file__).resolve().parents[1] / 'sample.csv'
        df = engine.validate(pd.read_csv(sample_path))
        m = engine.metrics(df)
        rm = engine.roadmap(m)
        plan = engine.generate_study_plan(rm, daily_minutes=75, days=5)
        self.assertEqual(len(plan), 5)
        self.assertEqual(plan[0]['Problems'], 3)
        md = engine.study_plan_markdown(plan)
        self.assertIn('# CodeCompass Personalised Study Plan', md)
        self.assertIn('Day 1:', md)

        milestones = engine.evaluate_milestones(df, m)
        self.assertEqual(len(milestones), 5)
        self.assertTrue(any(ms['achieved'] for ms in milestones))

    def test_progress_over_time(self):
        self.assertTrue(engine.progress_over_time(pd.DataFrame(columns=engine.COLUMNS)).empty)
        df = engine.validate(pd.DataFrame([
            ['2026-11-01', 'Arrays', 1000, 20, 0, 'failed'],
            ['2026-11-01', 'Arrays', 1000, 20, 0, 'solved'],
            ['2026-11-02', 'Arrays', 1000, 20, 0, 'solved'],
        ], columns=engine.COLUMNS))
        prog = engine.progress_over_time(df)
        self.assertEqual(len(prog), 2)
        self.assertAlmostEqual(prog.iloc[0]['Daily Success %'], 50.0)
        self.assertAlmostEqual(prog.iloc[1]['Daily Success %'], 100.0)
        self.assertAlmostEqual(prog.iloc[1]['Cumulative Success %'], 66.7)

    @patch('urllib.request.urlopen')
    def test_fetch_codeforces_history_mocked(self, mock_urlopen):
        mock_urlopen.return_value = _MockResponse({
            'status': 'OK',
            'result': [
                {
                    'creationTimeSeconds': 1700000000,
                    'verdict': 'WRONG_ANSWER',
                    'problem': {'contestId': 1, 'index': 'A', 'name': 'Two Sum', 'rating': 1200, 'tags': ['dp']},
                },
                {
                    'creationTimeSeconds': 1700000900,
                    'verdict': 'OK',
                    'problem': {'contestId': 1, 'index': 'A', 'name': 'Two Sum', 'rating': 1200, 'tags': ['dp']},
                },
                {
                    'creationTimeSeconds': 1700002000,
                    'verdict': 'TIME_LIMIT_EXCEEDED',
                    'problem': {'contestId': 2, 'index': 'B', 'name': 'Path', 'rating': 1500, 'tags': ['graphs']},
                },
            ],
        })
        df = engine.fetch_codeforces_history('demo_user', count=10)
        self.assertEqual(len(df), 2)
        dp_row = df[df['topic'] == 'Dynamic Programming'].iloc[0]
        self.assertEqual(dp_row['outcome'], 'solved')
        self.assertEqual(dp_row['retries'], 1)
        self.assertEqual(dp_row['mistake_type'], 'WA')
        graph_row = df[df['topic'] == 'Graphs'].iloc[0]
        self.assertEqual(graph_row['outcome'], 'failed')
        self.assertEqual(graph_row['mistake_type'], 'TLE')

    @patch('urllib.request.urlopen')
    def test_fetch_codeforces_history_error_paths(self, mock_urlopen):
        with self.assertRaises(ValueError):
            engine.fetch_codeforces_history('   ')

        mock_urlopen.return_value = _MockResponse({'status': 'FAILED', 'comment': 'handles: User not found'})
        with self.assertRaises(RuntimeError) as ctx:
            engine.fetch_codeforces_history('missing_user')
        self.assertIn('User not found', str(ctx.exception))

        mock_urlopen.return_value = _MockResponse({'status': 'OK', 'result': []})
        with self.assertRaises(ValueError):
            engine.fetch_codeforces_history('empty_user')

        mock_urlopen.side_effect = urllib.error.URLError('offline')
        with self.assertRaises(RuntimeError):
            engine.fetch_codeforces_history('offline_user')


if __name__ == '__main__':
    unittest.main()
