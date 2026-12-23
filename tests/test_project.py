import unittest
from unittest.mock import call, patch

from core.config import db_query
from core.role import Role
from services import project


class ProjectCountTests(unittest.TestCase):
    def test_project_counts_include_lead_counts_grouped_by_vendor(self):
        project_rows = [{"status": "open", "total": 2}]
        lead_rows = [
            {"vendor": "Consultant", "total": 3},
            {"vendor": "Indiamart", "total": 4},
        ]
        with patch.object(
            project,
            "execute_company_query",
            side_effect=[project_rows, lead_rows],
        ) as execute_query:
            result = project.count_project({"id": 5, "role": Role.Admin.value})

        self.assertEqual(
            result,
            {
                "project_counts": project_rows,
                "lead_counts_by_vendor": lead_rows,
            },
        )
        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["PROJECT"]["COUNT"]),
                call(db_query["LEAD"]["COUNT_BY_VENDOR"]),
            ],
        )

    def test_engineer_project_counts_remain_user_scoped(self):
        with patch.object(
            project,
            "execute_company_query",
            side_effect=[[], []],
        ) as execute_query:
            project.count_project({"id": 5, "role": Role.Engineer.value})

        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["PROJECT"]["COUNT_BY_USER"], 5),
                call(db_query["LEAD"]["COUNT_BY_VENDOR"]),
            ],
        )


if __name__ == "__main__":
    unittest.main()
