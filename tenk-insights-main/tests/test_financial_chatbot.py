import unittest
from pathlib import Path
from financial_chatbot import answer_query, load_records

DATA = Path(__file__).parents[1] / "data" / "financial_data.csv"

class FinancialChatbotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_records(DATA)

    def setUp(self):
        self.state = {}

    def ask(self, question):
        return answer_query(question, self.records, self.state)

    def test_company_metric_lookup(self):
        self.assertIn("$281,724 million", self.ask("What was Microsoft's total revenue in 2025?"))

    def test_year_of_year_change(self):
        self.assertIn("decreased by 46.1%", self.ask("How did Tesla net income change in 2025?"))

    def test_company_comparison(self):
        answer = self.ask("Compare Apple and Microsoft revenue in 2025")
        self.assertIn("Apple: $416,161 million", answer)
        self.assertIn("Microsoft: $281,724 million", answer)

    def test_contextual_follow_up(self):
        self.ask("What was Microsoft's revenue in 2025?")
        answer = self.ask("And net income?")
        self.assertIn("Microsoft's net income for FY2025", answer)
        self.assertIn("$101,832 million", answer)

    def test_explicit_year_is_respected(self):
        self.assertIn("$391,035 million", self.ask("What was Apple revenue in 2024?"))

    def test_missing_measure_clarifies(self):
        self.assertIn("Which measure do you mean", self.ask("Tell me about Microsoft in 2025"))

    def test_missing_company_clarifies(self):
        self.assertIn("Which company should I look up", self.ask("What was revenue in 2025?"))

    def test_unsupported_year_is_not_guessed(self):
        self.assertIn("Available fiscal years: 2023, 2024, 2025", self.ask("What was Apple's revenue in 2022?"))

    def test_growth_followup_respects_fiscal_year(self):
        self.ask("Microsoft revenue FY2024")
        self.assertIn("15.7%", self.ask("And growth?"))

    def test_unrelated_question_after_lookup(self):
        self.ask("Apple revenue 2025")
        self.assertIn("couldn't match", self.ask("Is it raining?"))

    def test_reset_forgets_company(self):
        self.ask("Tesla revenue 2024")
        self.ask("reset")
        self.assertIn("Which company", self.ask("Net income?"))

    def test_help(self):
        self.assertIn("Examples:", self.ask("help"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
