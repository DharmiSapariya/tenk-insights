"""Behaviour tests for the chatbot: multi-part questions, ratios, rankings, context and failure cases.

Several of these are regressions for answers that used to be silently wrong, such as a question about
two measures being answered for only one of them."""
import copy
import re
import unittest

from finance import AMOUNT_MEASURES, DATA_PATH, MEASURES, find_row, format_value, load_records, value_of
from financial_chatbot import answer_query


class ChatbotTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_records(DATA_PATH)

    def setUp(self):
        self.state = {}

    def ask(self, question, records=None):
        return answer_query(question, records or self.records, self.state)


class LookupAccuracyTests(ChatbotTestCase):
    def test_every_amount_for_every_company_year_is_answered_exactly(self):
        words = {"revenue": "revenue", "net income": "net income", "operating cash flow": "operating cash flow",
                 "total assets": "total assets", "total liabilities": "total liabilities"}
        for row in self.records:
            for measure in AMOUNT_MEASURES:
                state = {}
                answer = answer_query(f"{row['company']} {words[measure.key]} FY{row['fiscal_year']}", self.records, state)
                expected = format_value(value_of(row, measure), "usd_m")
                self.assertIn(expected, answer, f"{row['company']} {row['fiscal_year']} {measure.key}")
                self.assertIn(row["sec_10k_url"], answer)

    def test_answers_include_the_fiscal_year_end_date(self):
        self.assertIn("fiscal year ended 2025-09-27", self.ask("Apple revenue 2025"))

    def test_ticker_symbols_work(self):
        self.assertIn("$281,724 million", self.ask("MSFT revenue 2025"))

    def test_two_digit_fiscal_year(self):
        self.assertIn("FY2025", self.ask("Apple revenue FY25"))

    def test_latest_and_last_year_mean_the_most_recent_fiscal_year(self):
        self.assertIn("FY2025", self.ask("What was Tesla's revenue last year?"))
        self.assertIn("FY2025", self.ask("Tesla's latest net income"))
        self.assertNotIn("decreased", self.ask("Tesla's revenue last year"))   # a lookup, not a growth question

    def test_possessive_and_punctuation_do_not_matter(self):
        self.assertIn("$416,161 million", self.ask("apple's  REVENUE, in 2025???"))


class MultiPartQuestionTests(ChatbotTestCase):
    def test_two_measures_for_one_company_answers_both(self):
        answer = self.ask("Apple net income vs operating cash flow 2025")
        self.assertIn("$112,010 million", answer)
        self.assertIn("$111,482 million", answer)

    def test_two_measures_two_companies_answers_both_measures(self):
        answer = self.ask("Compare Apple and Tesla net income and revenue 2025")
        for text in ("$112,010 million", "$3,855 million", "$416,161 million", "$94,827 million"):
            self.assertIn(text, answer)

    def test_the_readme_question_is_answered(self):
        answer = self.ask("Did Apple's cash from operations rise with earnings in FY2025?")
        self.assertIn("operating cash flow decreased by 5.7%", answer)
        self.assertIn("net income increased by 19.5%", answer)

    def test_growth_comparison_names_both_companies(self):
        answer = self.ask("Did Microsoft's profit grow more than Apple's in 2025?")
        self.assertIn("Microsoft: +15.5%", answer)
        self.assertIn("Apple: +19.5%", answer)
        self.assertIn("Higher: Apple", answer)

    def test_comparison_without_the_word_compare(self):
        answer = self.ask("Apple and Microsoft revenue 2025")
        self.assertIn("Apple: $416,161 million", answer)
        self.assertIn("Microsoft: $281,724 million", answer)

    def test_comparison_mentions_different_fiscal_year_ends(self):
        self.assertIn("fiscal years end on different dates", self.ask("Compare Apple and Microsoft revenue in 2025"))

    def test_comparison_lists_every_source(self):
        answer = self.ask("Compare Apple and Microsoft revenue in 2025")
        self.assertIn("aapl-20250927.htm", answer)
        self.assertIn("msft-20250630.htm", answer)


class GrowthTests(ChatbotTestCase):
    def test_readme_growth_table_values(self):
        expected = {("Apple", "revenue"): "6.4%", ("Apple", "net income"): "19.5%",
                    ("Apple", "operating cash flow"): "5.7%", ("Microsoft", "revenue"): "14.9%",
                    ("Microsoft", "net income"): "15.5%", ("Microsoft", "operating cash flow"): "14.9%",
                    ("Tesla", "revenue"): "2.9%", ("Tesla", "net income"): "46.1%",
                    ("Tesla", "operating cash flow"): "1.2%"}
        for (company, measure), figure in expected.items():
            self.assertIn(figure, answer_query(f"{company} {measure} growth 2025", self.records, {}))

    def test_span_across_two_years(self):
        answer = self.ask("Apple revenue growth from 2023 to 2025")
        self.assertIn("8.6%", answer)
        self.assertIn("FY2023", answer)

    def test_compound_growth(self):
        self.assertIn("4.2%", self.ask("Apple revenue CAGR"))
        self.assertIn("shrank", self.ask("Tesla revenue CAGR"))

    def test_trend_lists_every_year(self):
        answer = self.ask("Show Tesla net income trend")
        for text in ("FY2023 $14,974 million", "FY2024 $7,153 million", "FY2025 $3,855 million"):
            self.assertIn(text, answer)

    def test_growth_needs_a_prior_year(self):
        self.assertIn("I need FY2022 data", self.ask("Apple revenue growth in 2023"))

    def test_zero_baseline_is_not_divided(self):
        records = copy.deepcopy(self.records)
        find_row(records, "Apple", 2024)["net_income_usd_millions"] = 0.0
        self.assertIn("zero or negative", self.ask("Apple net income growth 2025", records))

    def test_negative_baseline_is_not_given_a_percentage(self):
        records = copy.deepcopy(self.records)
        find_row(records, "Tesla", 2024)["net_income_usd_millions"] = -500.0
        answer = self.ask("Tesla net income change 2025", records)
        self.assertIn("zero or negative", answer)
        self.assertNotIn("%", answer.split("because")[0])

    def test_ratio_change_is_reported_in_percentage_points(self):
        answer = self.ask("Apple liabilities to assets ratio change 2025")
        self.assertIn("decreased by 4.9 percentage points", answer)


class RatioAndRankingTests(ChatbotTestCase):
    def test_profit_margin_is_a_ratio_not_net_income(self):
        answer = self.ask("What is the profit margin of Apple in 2025?")
        self.assertIn("26.9%", answer)
        self.assertNotIn("$", answer)

    def test_cash_conversion(self):
        self.assertIn("1.34x", self.ask("Microsoft cash conversion 2025"))

    def test_highest_revenue(self):
        answer = self.ask("Which company had the highest revenue in 2025?")
        self.assertRegex(answer, r"Apple.*Microsoft.*Tesla")

    def test_lowest_profit_margin(self):
        answer = self.ask("Which company had the lowest profit margin in 2024?")
        self.assertRegex(answer, r"lowest first: Tesla")

    def test_fastest_growing_revenue(self):
        answer = self.ask("Which company had the fastest revenue growth in 2025?")
        self.assertRegex(answer, r"highest first: Microsoft.*Apple.*Tesla")

    def test_most_recent_is_a_year_not_a_ranking(self):
        answer = self.ask("Apple's most recent revenue")
        self.assertNotIn("highest first", answer)
        self.assertIn("FY2025", answer)


class ContextTests(ChatbotTestCase):
    def test_follow_up_with_new_company_keeps_measure_and_year(self):
        self.ask("Tesla revenue 2024")
        answer = self.ask("how about Apple")
        self.assertIn("Apple's total revenue for FY2024", answer)

    def test_follow_up_with_new_year(self):
        self.ask("Apple revenue 2025")
        self.assertIn("FY2024", self.ask("what about 2024"))

    def test_growth_follow_up_after_a_comparison_keeps_both_companies(self):
        self.ask("Compare Apple and Microsoft revenue in 2025")
        answer = self.ask("and growth?")
        self.assertIn("Apple: +6.4%", answer)
        self.assertIn("Microsoft: +14.9%", answer)

    def test_measure_follow_up_after_a_comparison(self):
        self.ask("Compare Apple and Microsoft revenue in 2025")
        answer = self.ask("and net income?")
        self.assertIn("Apple: $112,010 million", answer)

    def test_failed_answer_does_not_change_the_context(self):
        self.ask("Apple revenue 2025")
        self.ask("Tesla revenue 2019")          # no such year
        self.assertIn("Apple's net income for FY2025", self.ask("And net income?"))

    def test_ranking_does_not_overwrite_the_remembered_company(self):
        self.ask("Apple revenue 2025")
        self.ask("Which company had the highest profit margin?")
        self.assertIn("Apple's net income", self.ask("And net income?"))

    def test_reset_clears_everything(self):
        self.ask("Apple revenue 2025")
        self.ask("reset")
        self.assertEqual(self.state, {})


class RefusalAndErrorTests(ChatbotTestCase):
    def test_why_questions_are_declined_with_a_filing_link(self):
        self.ask("Apple net income 2025")
        answer = self.ask("why did it change?")
        self.assertIn("not why", answer)
        self.assertIn("aapl-20250927.htm", answer)

    def test_why_is_declined_even_with_no_context(self):
        self.assertIn("not why", self.ask("Why is Tesla doing badly?"))

    def test_unsupported_measures_are_named(self):
        for question in ("Tesla gross profit 2025", "Apple free cash flow", "Microsoft EPS 2025",
                         "Apple stock price", "Will Tesla revenue grow next year?"):
            answer = self.ask(question)
            self.assertNotRegex(answer, r"\$\d", question)
            self.assertIn("dataset", answer, question)

    def test_debt_is_not_silently_replaced_by_liabilities(self):
        answer = self.ask("How much debt does Tesla have?")
        self.assertIn("broader than debt", answer)
        self.assertNotRegex(answer, r"\$\d")

    def test_unknown_year_lists_available_years(self):
        self.assertIn("Available fiscal years: 2023, 2024, 2025", self.ask("Microsoft revenue in 2030"))

    def test_unknown_company_is_not_guessed(self):
        answer = self.ask("What was Amazon's revenue in 2025?")
        self.assertIn("Which company", answer)

    def test_blank_cell_gives_a_clear_message_not_zero(self):
        records = copy.deepcopy(self.records)
        find_row(records, "Apple", 2025)["net_income_usd_millions"] = None
        answer = self.ask("Apple net income 2025", records)
        self.assertIn("no net income figure", answer)
        self.assertNotIn("$0", answer)

    def test_gibberish_and_empty_input(self):
        self.assertIn("couldn't match", self.ask("asdf qwer"))
        self.assertIn("Examples:", self.ask("   "))

    def test_very_long_input_does_not_crash(self):
        self.assertIn("couldn't match", self.ask("blah " * 5000))

    def test_every_numeric_claim_in_an_answer_exists_in_the_data(self):
        """Any '$N million' in any answer must be a real figure from the CSV (guards against invented numbers)."""
        known = {f"{value_of(r, m):,.0f}" for r in self.records for m in AMOUNT_MEASURES}
        questions = ["Compare Apple and Tesla net income and revenue 2025", "Apple revenue trend", "Tesla cash flow 2024",
                     "Which company had the highest revenue?", "Microsoft assets and liabilities 2025",
                     "Apple net income growth 2025"]
        for question in questions:
            for amount in re.findall(r"\$([\d,]+) million", self.ask(question)):
                self.assertIn(amount, known, question)


class DefinitionTests(ChatbotTestCase):
    def test_definition_has_no_figures(self):
        answer = self.ask("What is operating cash flow?")
        self.assertIn("cash", answer.lower())
        self.assertNotRegex(answer, r"\$\d")

    def test_formula_questions(self):
        self.assertIn("net income / total revenue", self.ask("How is profit margin calculated?"))

    def test_a_company_question_is_not_mistaken_for_a_definition(self):
        self.assertIn("$281,724 million", self.ask("What is Microsoft's revenue in 2025?"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
