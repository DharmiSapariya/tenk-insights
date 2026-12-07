"""Tests for data loading and the calculations in finance.py."""
import csv
import tempfile
import unittest
from pathlib import Path

from finance import (AMOUNT_MEASURES, DATA_PATH, MEASURES, available_years, cagr, change_between, company_names,
                     find_row, format_value, load_records, pct_change, value_of)

HEADER = ("company,ticker,fiscal_year,fiscal_year_end,total_revenue_usd_millions,net_income_usd_millions,"
          "total_assets_usd_millions,total_liabilities_usd_millions,operating_cash_flow_usd_millions,"
          "sec_10k_url,source_note\n")
GOOD_ROW = "Acme,ACM,2024,2024-12-31,100,10,200,80,15,https://example.com/10k,test row\n"


def temp_csv(body: str) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(body)
    handle.close()
    return Path(handle.name)


class LoaderTests(unittest.TestCase):
    def test_real_dataset_loads_with_typed_values(self):
        records = load_records(DATA_PATH)
        self.assertEqual(len(records), 9)
        self.assertIsInstance(records[0]["fiscal_year"], int)
        self.assertIsInstance(records[0]["total_revenue_usd_millions"], float)

    def test_missing_column_is_named(self):
        path = temp_csv("company,ticker\nAcme,ACM\n")
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            load_records(path)

    def test_non_numeric_value_reports_row_number(self):
        path = temp_csv(HEADER + GOOD_ROW.replace(",100,", ",abc,"))
        with self.assertRaisesRegex(ValueError, "Row 2.*total_revenue_usd_millions"):
            load_records(path)

    def test_bad_fiscal_year_reports_row_number(self):
        path = temp_csv(HEADER + GOOD_ROW.replace(",2024,", ",FY24,", 1))
        with self.assertRaisesRegex(ValueError, "Row 2.*fiscal_year"):
            load_records(path)

    def test_duplicate_company_year_is_rejected(self):
        path = temp_csv(HEADER + GOOD_ROW + GOOD_ROW)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_records(path)

    def test_empty_file_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "No financial records"):
            load_records(temp_csv(HEADER))

    def test_blank_cell_becomes_none_not_zero(self):
        path = temp_csv(HEADER + GOOD_ROW.replace(",10,200,", ",,200,"))
        record = load_records(path)[0]
        self.assertIsNone(record["net_income_usd_millions"])
        self.assertIsNone(value_of(record, MEASURES["profit margin"]))

    def test_thousands_separator_in_cell_is_accepted(self):
        path = temp_csv(HEADER + GOOD_ROW.replace(",100,", ',"1,000",', 1))
        self.assertEqual(load_records(path)[0]["total_revenue_usd_millions"], 1000.0)


class CalculationTests(unittest.TestCase):
    def test_pct_change(self):
        self.assertAlmostEqual(pct_change(100, 150), 50.0)
        self.assertAlmostEqual(pct_change(200, 100), -50.0)

    def test_pct_change_refuses_meaningless_bases(self):
        self.assertIsNone(pct_change(0, 10))
        self.assertIsNone(pct_change(-5, 10))
        self.assertIsNone(pct_change(None, 10))
        self.assertIsNone(pct_change(10, None))

    def test_cagr(self):
        self.assertAlmostEqual(cagr(100, 121, 2), 10.0)
        self.assertIsNone(cagr(100, 121, 0))
        self.assertIsNone(cagr(0, 121, 2))
        self.assertIsNone(cagr(100, -5, 2))

    def test_ratio_change_is_a_difference_not_a_percentage(self):
        change, unit = change_between(20.0, 25.0, MEASURES["profit margin"])
        self.assertEqual((change, unit), (5.0, "pp"))

    def test_amount_change_is_a_percentage(self):
        change, unit = change_between(100.0, 110.0, MEASURES["revenue"])
        self.assertAlmostEqual(change, 10.0)
        self.assertEqual(unit, "%")

    def test_format_value(self):
        self.assertEqual(format_value(281724, "usd_m"), "$281,724 million (about $281.7 billion)")
        self.assertEqual(format_value(500, "usd_m"), "$500 million")
        self.assertEqual(format_value(281724, "usd_m", billions=False), "$281,724 million")
        self.assertEqual(format_value(26.94, "pct"), "26.9%")
        self.assertEqual(format_value(1.336, "x"), "1.34x")
        self.assertEqual(format_value(None, "pct"), "n/a")


class DatasetIntegrityTests(unittest.TestCase):
    """Checks on the bundled CSV. They cannot prove the figures match the filings, only that the file is coherent."""

    @classmethod
    def setUpClass(cls):
        cls.records = load_records(DATA_PATH)

    def test_three_companies_three_years_each(self):
        self.assertEqual(company_names(self.records), ["Microsoft", "Tesla", "Apple"])
        self.assertEqual(available_years(self.records), [2023, 2024, 2025])
        for company in company_names(self.records):
            self.assertEqual(sum(1 for r in self.records if r["company"] == company), 3)

    def test_every_amount_is_present_and_positive(self):
        for row in self.records:
            for measure in AMOUNT_MEASURES:
                self.assertGreater(row[measure.column], 0, f"{row['company']} {row['fiscal_year']} {measure.key}")

    def test_every_row_links_to_an_sec_filing(self):
        for row in self.records:
            self.assertTrue(row["sec_10k_url"].startswith("https://www.sec.gov/Archives/edgar/data/"), row["company"])

    def test_fiscal_year_end_date_matches_the_fiscal_year(self):
        for row in self.records:
            self.assertEqual(row["fiscal_year_end"][:4], str(row["fiscal_year"]))

    def test_net_income_is_below_revenue(self):
        for row in self.records:
            self.assertLess(row["net_income_usd_millions"], row["total_revenue_usd_millions"])

    def test_values_match_an_independent_read_of_the_csv(self):
        with open(DATA_PATH, newline="", encoding="utf-8-sig") as stream:
            raw = {(r["company"], int(r["fiscal_year"])): r for r in csv.DictReader(stream)}
        for (company, year), expected in raw.items():
            row = find_row(self.records, company, year)
            for measure in AMOUNT_MEASURES:
                self.assertEqual(value_of(row, measure), float(expected[measure.column]))

    def test_ratios_for_fy2025_match_the_published_results_table(self):
        # docs/results.md lists these margins and ratios.
        expected = {"Microsoft": (36.1, 44.5), "Tesla": (4.1, 39.9), "Apple": (26.9, 79.5)}
        for company, (margin, leverage) in expected.items():
            row = find_row(self.records, company, 2025)
            self.assertAlmostEqual(value_of(row, MEASURES["profit margin"]), margin, places=1)
            self.assertAlmostEqual(value_of(row, MEASURES["liabilities to assets"]), leverage, places=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
