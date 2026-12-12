import datetime
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class TestApp(unittest.TestCase):
    def setUp(self):
        self.app_path = str(Path(__file__).resolve().parents[1] / 'app.py')

    def test_initial_render_tabs_and_adaptation(self):
        at = AppTest.from_file(self.app_path).run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(len(at.error), 0)
        self.assertEqual(len(at.tabs), 5)
        self.assertEqual([m.value for m in at.metric[:4]], ['64', '53%', '2/8', '6'])

        # Log 5 clean solved Recursion attempts and verify roadmap adapts
        for _ in range(5):
            at.sidebar.selectbox[0].set_value('Recursion')
            at.sidebar.selectbox[1].set_value('solved')
            at.sidebar.selectbox[2].set_value('none')
            at.sidebar.number_input[0].set_value(15)
            at.sidebar.number_input[1].set_value(0)
            at.sidebar.button[-1].click().run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual([m.value for m in at.metric[:4]], ['69', '57%', '3/8', '5'])

    def test_progress_boundary_dates_and_filters(self):
        at = AppTest.from_file(self.app_path).run()
        at.date_input[0].set_value(datetime.date(2026, 10, 1)).run()
        self.assertEqual(len(at.exception), 0)
        at.date_input[0].set_value(datetime.date(2026, 12, 1)).run()
        self.assertEqual(len(at.exception), 0)
        # Filter history by outcome
        at.multiselect[1].set_value(['failed']).run()
        self.assertEqual(len(at.exception), 0)


if __name__ == '__main__':
    unittest.main()
