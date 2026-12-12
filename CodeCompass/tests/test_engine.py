import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine


class TestEngine(unittest.TestCase):
    def test_validate_sample_csv_backward_compatible(self):
        sample_path = Path(__file__).resolve().parents[1] / 'sample.csv'
        df = engine.validate(pd.read_csv(sample_path))
        self.assertEqual(len(df), 64)
        self.assertIn('mistake_type', df.columns)
        self.assertTrue((df['mistake_type'] == 'none').all())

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
        # Strong Arrays, weak Recursion (<50), moderate Memoization (50-65), weak DP (<50)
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
        self.assertEqual(by_topic['Recursion']['Practice rating'], 1200)  # 1400 - 200
        self.assertEqual(by_topic['Recursion']['Top mistake'], 'WA')
        self.assertEqual(by_topic['Dynamic Programming']['Practice rating'], 1400)  # 1600 - 200

    def test_progress_over_time(self):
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


if __name__ == '__main__':
    unittest.main()
