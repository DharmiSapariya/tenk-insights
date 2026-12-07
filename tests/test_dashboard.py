"""Runs the Streamlit dashboard headlessly. Skipped when Streamlit is not installed."""
import logging
import unittest
from pathlib import Path

try:
    from streamlit.testing.v1 import AppTest
except ImportError:                                   # the chatbot and tests work without Streamlit
    AppTest = None

logging.getLogger("streamlit").setLevel(logging.ERROR)   # silences a harmless "no ScriptRunContext" warning

DASHBOARD = str(Path(__file__).parents[1] / "dashboard.py")


@unittest.skipIf(AppTest is None, "streamlit is not installed (pip install -r requirements.txt)")
class DashboardTests(unittest.TestCase):
    def run_app(self):
        return AppTest.from_file(DASHBOARD, default_timeout=30).run()

    def test_loads_without_errors(self):
        app = self.run_app()
        self.assertEqual(len(app.exception), 0, [e.value for e in app.exception])
        self.assertEqual(app.title[0].value, "Tenk Insights")
        self.assertEqual([tab.label for tab in app.tabs], ["Overview", "Trends", "Compare", "Ask", "Sources"])

    def test_overview_cards_match_the_data(self):
        app = self.run_app()
        values = {(m.label, m.value, m.delta) for m in app.metric}
        self.assertIn(("Total revenue", "$416.2B", "+6.4% vs FY2024"), values)
        self.assertIn(("Net income", "$3.9B", "-46.1% vs FY2024"), values)
        self.assertIn(("Operating cash flow", "$111.5B", "-5.7% vs FY2024"), values)

    def test_changing_the_year_to_the_first_year_drops_the_deltas(self):
        app = self.run_app()
        app.sidebar.selectbox[1].select(2023).run()      # the fiscal year selector
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(all(m.delta is None or m.delta == "" for m in app.metric))

    def test_deselecting_every_company_shows_a_message_instead_of_crashing(self):
        app = self.run_app()
        app.sidebar.multiselect[0].set_value([]).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("at least one company" in i.value for i in app.info))

    def test_every_measure_renders(self):
        app = self.run_app()
        for option in app.sidebar.selectbox[0].options:
            app.sidebar.selectbox[0].select_index(app.sidebar.selectbox[0].options.index(option)).run()
            self.assertEqual(len(app.exception), 0, option)

    def test_chat_answers_and_keeps_context(self):
        app = self.run_app()
        app.chat_input[0].set_value("Tesla revenue 2025").run()
        app.chat_input[0].set_value("how about Apple").run()
        self.assertEqual(len(app.exception), 0)
        text = " ".join(m.markdown[0].value for m in app.chat_message)
        self.assertIn("Apple's total revenue for FY2025", text.replace("\\$", "$"))

    def test_dollar_signs_are_escaped_in_chat(self):
        app = self.run_app()
        app.chat_input[0].set_value("Apple revenue 2025").run()
        self.assertIn("\\$416,161 million", app.chat_message[1].markdown[0].value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
