import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from core.role import Role
from schemas.visit import CreateVisit
from services import visit as visit_service
from utility.statemgmt import state


class VisitOutcomeTests(unittest.TestCase):
    def test_admin_reports_include_consolidated_and_employee_visit_data(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "visits.db"
            connection = sqlite3.connect(database_path)
            connection.row_factory = sqlite3.Row
            connection.execute(
                "CREATE TABLE test_user (id INTEGER PRIMARY KEY, name TEXT, role INTEGER)"
            )
            connection.executemany(
                "INSERT INTO test_user (id, name, role) VALUES (?, ?, ?)",
                [(1, "Asha", Role.Sales.value), (2, "Ravi", Role.Sales.value)],
            )
            connection.execute(
                """
                CREATE TABLE test_visit (
                    id INTEGER PRIMARY KEY,
                    visit_date TEXT NOT NULL,
                    state TEXT NOT NULL,
                    city TEXT NOT NULL,
                    visit_location TEXT NOT NULL,
                    address TEXT NOT NULL,
                    contacted_person TEXT NOT NULL,
                    designation TEXT,
                    outcome TEXT NOT NULL,
                    remark TEXT NOT NULL,
                    created_by INTEGER NOT NULL,
                    created_date TEXT NOT NULL
                )
                """
            )
            connection.executemany(
                """
                INSERT INTO test_visit (
                    id, visit_date, state, city, visit_location, address,
                    contacted_person, designation, outcome, remark, created_by,
                    created_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        1, "2026-11-02", "State", "City", '{"latitude":1,"longitude":2}',
                        "Office", "Contact", None, "Positive", "Visited", 1,
                        "2026-11-02 10:00:00",
                    ),
                    (
                        2, "2026-11-03", "State", "City", '{"latitude":3,"longitude":4}',
                        "Shop", "Contact", "Owner", "Follow-up", "Return", 1,
                        "2026-11-03 10:00:00",
                    ),
                    (
                        3, "2026-10-30", "State", "City", '{"latitude":5,"longitude":6}',
                        "Office", "Contact", None, "Positive", "Visited", 1,
                        "2026-10-30 10:00:00",
                    ),
                    (
                        4, "2025-11-03", "State", "City", '{"latitude":7,"longitude":8}',
                        "Shop", "Contact", "Owner", "Negative", "Return", 2,
                        "2025-11-03 10:00:00",
                    ),
                ],
            )
            connection.commit()
            connection.close()

            original_state = state.value
            state.setvalue("test")
            userinfo = {"id": 99, "role": Role.Admin.value, "company_code": "test"}
            try:
                def get_test_database():
                    connection = sqlite3.connect(database_path)
                    connection.row_factory = sqlite3.Row
                    return connection

                with patch.object(
                    visit_service,
                    "get_db",
                    side_effect=get_test_database,
                ):
                    consolidated = visit_service.fetch_consolidated_visits(userinfo)
                    individual = visit_service.fetch_employee_visits(userinfo, 1)
                    all_visits = visit_service.fetch_visits(userinfo)
                    november_visits = visit_service.fetch_visits(
                        userinfo, month=11, year=2026
                    )
                    visits_from_2025 = visit_service.fetch_visits(
                        userinfo, year=2025
                    )
                    with self.assertRaises(HTTPException):
                        visit_service.fetch_visits(userinfo, month=11)
                    november = visit_service.fetch_consolidated_visits(
                        userinfo, month=11, year=2026
                    )
                    employee_november = visit_service.fetch_employee_visits(
                        userinfo, 1, month=11, year=2026
                    )
                    employee_2025 = visit_service.fetch_employee_visits(
                        userinfo, 2, year=2025
                    )
            finally:
                state.setvalue(original_state)

        self.assertEqual(len(consolidated), 2)
        self.assertEqual(consolidated[0]["employee_name"], "Asha")
        self.assertEqual(consolidated[0]["total_visits"], 3)
        self.assertEqual(consolidated[0]["positive_visits"], 2)
        self.assertEqual(consolidated[0]["follow_up_visits"], 1)
        self.assertEqual(consolidated[1]["total_visits"], 1)
        self.assertEqual(len(individual), 3)
        self.assertEqual(individual[0]["sales_person_id"], 1)
        self.assertEqual(individual[0]["location"], {"latitude": 3, "longitude": 4})
        self.assertEqual(len(all_visits), 4)
        self.assertEqual(len(november_visits), 2)
        self.assertEqual(len(visits_from_2025), 1)
        self.assertEqual(november[0]["total_visits"], 2)
        self.assertEqual(november[1]["total_visits"], 0)
        self.assertEqual(len(employee_november), 2)
        self.assertEqual(len(employee_2025), 1)

    def test_negative_outcome_is_accepted_and_migrated_tables_can_store_it(self):
        payload = {
            "visit_date": "2026-11-03",
            "state": "Test",
            "city": "Test",
            "location": {"latitude": 0, "longitude": 0},
            "address": "Test",
            "contacted_person": "Test",
            "outcome": "Negative",
            "remark": "Test",
        }
        visit = CreateVisit.model_validate(payload)
        self.assertEqual(visit.outcome, "Negative")

        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "visits.db"
            connection = sqlite3.connect(database_path)
            connection.execute(
                """
                CREATE TABLE test_visit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    visit_date TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT '',
                    city TEXT NOT NULL DEFAULT '',
                    visit_location TEXT NOT NULL,
                    contacted_person TEXT NOT NULL,
                    designation TEXT,
                    outcome TEXT NOT NULL
                        CHECK(outcome IN ('Positive', 'Follow-up', 'Not Interested')),
                    remark TEXT NOT NULL,
                    created_by INTEGER NOT NULL,
                    created_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                INSERT INTO test_visit (
                    visit_date, visit_location, contacted_person, outcome, remark, created_by
                ) VALUES ('2026-11-02', '{}', 'Contact', 'Not Interested', 'Old row', 1)
                """
            )
            connection.execute(
                "CREATE TABLE test_user (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO test_user (id, name) VALUES (1, 'Salesperson')"
            )
            connection.commit()
            connection.close()

            def get_test_database():
                connection = sqlite3.connect(database_path)
                connection.row_factory = sqlite3.Row
                return connection

            original_state = state.value
            state.setvalue("test")
            try:
                with (
                    patch.object(visit_service, "get_db", get_test_database),
                ):
                    visit_service.ensure_visit_schema("Test")
                    state.setvalue("other")
                    self.assertEqual(
                        visit_service._company_alias({"id": 1}), "other"
                    )
                    result = visit_service.create_visit(
                        visit, {"id": 1, "company_code": "test"}
                    )
                    visits = visit_service.fetch_visits(
                        {
                            "id": 1,
                            "role": Role.Admin.value,
                            "company_code": "test",
                        }
                    )
            finally:
                state.setvalue(original_state)

            connection = sqlite3.connect(database_path)
            outcomes = connection.execute(
                "SELECT outcome FROM test_visit ORDER BY id"
            ).fetchall()
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(test_visit)")
            }
            connection.close()

        self.assertEqual(outcomes, [("Not Interested",), ("Negative",)])
        self.assertIn("address", columns)
        self.assertEqual(result, {"visit_id": 2})
        self.assertEqual(len(visits), 2)
        self.assertEqual(visits[0]["sales_person_name"], "Salesperson")


if __name__ == "__main__":
    unittest.main()
