import sqlite3
import unittest
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException

from services import sales_entry


class SalesEntryReportTests(unittest.TestCase):
    def test_sales_entries_return_total_sales_by_month(self):
        def execute_grouped_query(query, *parameters):
            with sqlite3.connect(":memory:") as connection:
                connection.executescript(
                    "CREATE TABLE acme_sales_entry "
                    "(created_by INTEGER, entry_date TEXT, po_received_amount NUMERIC);"
                    "CREATE TABLE acme_user (id INTEGER, name TEXT);"
                    "CREATE TABLE acme_sales_monthly_target "
                    "(salesperson_id INTEGER, month INTEGER, year INTEGER, target_amount NUMERIC);"
                    "INSERT INTO acme_user VALUES (7, 'Asha'), (8, 'Ravi');"
                    "INSERT INTO acme_sales_entry VALUES "
                    "(7, '2026-01-10', 100), (7, '2026-01-20', 200), "
                    "(7, '2026-02-01', 75), (8, '2026-01-25', 999), "
                    "(8, '2026-03-05', 25);"
                    "INSERT INTO acme_sales_monthly_target VALUES "
                    "(7, 1, 2026, 1000), (7, 2, 2026, 500), (8, 1, 2026, 1500);"
                )
                cursor = connection.execute(
                    query.replace("<>", "acme"),
                    parameters,
                )
                return [
                    dict(zip((column[0] for column in cursor.description), row))
                    for row in cursor.fetchall()
                ]

        with (
            patch.object(sales_entry, "create_table") as create_table,
            patch.object(
                sales_entry,
                "execute_company_query",
                side_effect=execute_grouped_query,
            ) as execute_query,
        ):
            result = sales_entry.fetch_sales_entries(
                {"id": 1, "role": sales_entry.Role.Admin.value},
                year=2026,
                group_by_month=True,
            )

        self.assertEqual(
            result,
            [
                {
                    "sales_person_id": 7,
                    "sales_person_name": "Asha",
                    "year": 2026,
                    "month": 1,
                    "total_sales": 300,
                    "monthly_target_sales": 1000,
                },
                {
                    "sales_person_id": 8,
                    "sales_person_name": "Ravi",
                    "year": 2026,
                    "month": 1,
                    "total_sales": 999,
                    "monthly_target_sales": 1500,
                },
                {
                    "sales_person_id": 7,
                    "sales_person_name": "Asha",
                    "year": 2026,
                    "month": 2,
                    "total_sales": 75,
                    "monthly_target_sales": 500,
                },
                {
                    "sales_person_id": 8,
                    "sales_person_name": "Ravi",
                    "year": 2026,
                    "month": 3,
                    "total_sales": 25,
                    "monthly_target_sales": None,
                },
            ],
        )
        create_table.assert_any_call(
            sales_entry.db_query["INCENTIVE"]["CREATE_MONTHLY_TARGET"]
        )
        self.assertEqual(
            execute_query.call_args.args[0],
            sales_entry.db_query["SALES_ENTRY"]["SELECT_TOTAL_BY_MONTH"],
        )

    def test_month_grouping_rejects_specific_month_filter(self):
        with (
            patch.object(sales_entry, "create_table"),
            patch.object(sales_entry, "execute_company_query") as execute_query,
            self.assertRaises(HTTPException) as error,
        ):
            sales_entry.fetch_sales_entries(
                {"id": 7, "role": sales_entry.Role.Sales.value},
                month=1,
                group_by_month=True,
            )

        self.assertEqual(error.exception.status_code, 422)
        execute_query.assert_not_called()

    def test_targets_report_includes_all_months_for_each_salesperson(self):
        rows = [
            {
                "user_id": 1,
                "salesperson_name": "Asha",
                "month": 2,
                "target_amount": 1500,
            },
            {
                "user_id": 1,
                "salesperson_name": "Asha",
                "month": 7,
                "target_amount": 2500,
            },
            {
                "user_id": 2,
                "salesperson_name": "Ravi",
                "month": None,
                "target_amount": None,
            },
        ]
        with (
            patch.object(sales_entry, "_create_incentive_tables"),
            patch.object(sales_entry, "execute_company_query", return_value=rows),
        ):
            result = sales_entry.fetch_sales_targets(2026)

        self.assertEqual(len(result), 2)
        self.assertEqual(len(result[0]["monthly_targets"]), 12)
        self.assertIsNone(result[0]["monthly_targets"][0]["target_amount"])
        self.assertEqual(result[0]["monthly_targets"][1]["target_amount"], 1500.0)
        self.assertEqual(result[0]["monthly_targets"][6]["target_amount"], 2500.0)
        self.assertTrue(
            all(target["target_amount"] is None for target in result[1]["monthly_targets"])
        )

    def test_performance_report_returns_achievement_and_incentive(self):
        rows = [
            {
                "user_id": 1,
                "salesperson_name": "Asha",
                "target_amount": 1000,
                "annual_salary": 12000,
                "sales_amount": 750,
            },
            {
                "user_id": 2,
                "salesperson_name": "Ravi",
                "target_amount": None,
                "annual_salary": None,
                "sales_amount": 200,
            },
        ]
        with (
            patch.object(sales_entry, "_create_incentive_tables"),
            patch.object(sales_entry, "create_table") as create_table,
            patch.object(sales_entry, "execute_company_query", return_value=rows),
        ):
            result = sales_entry.fetch_sales_performance(3, 2026)

        create_table.assert_called_once_with(sales_entry.db_query["SALES_ENTRY"]["CREATE"])
        self.assertEqual(result[0]["achievement_percentage"], 75.0)
        self.assertEqual(result[0]["incentive_amount"], 0.0)
        self.assertEqual(result[0]["total_monthly_pay"], 1000.0)
        self.assertEqual(result[1]["sales_amount"], 200.0)
        self.assertIsNone(result[1]["achievement_percentage"])
        self.assertIsNone(result[1]["incentive_amount"])

    def test_incentive_uses_requested_achievement_tiers(self):
        cases = [
            (999, 0.0),
            (1000, 500.0),
            (1499, 500.0),
            (1500, 750.0),
            (1999, 750.0),
            (2000, 1000.0),
            (2500, 1000.0),
        ]

        for sales_amount, expected_incentive in cases:
            with self.subTest(sales_amount=sales_amount):
                result = sales_entry._calculate_incentive_amounts(
                    Decimal(str(sales_amount)),
                    Decimal("1000"),
                    Decimal("12000"),
                )
                self.assertEqual(result["incentive_amount"], expected_incentive)


if __name__ == "__main__":
    unittest.main()