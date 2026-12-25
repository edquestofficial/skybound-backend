import unittest
from unittest.mock import call, patch

from core.config import db_query
from core.role import Role
from services import project


class ProjectCountTests(unittest.TestCase):
    def test_project_counts_only_include_project_counts(self):
        project_rows = [{"status": "open", "total": 2}]
        with patch.object(
            project,
            "execute_company_query",
            return_value=project_rows,
        ) as execute_query:
            result = project.count_project({"id": 5, "role": Role.Admin.value})

        self.assertEqual(result, project_rows)
        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["PROJECT"]["COUNT"]),
            ],
        )

    def test_engineer_project_counts_remain_user_scoped(self):
        with patch.object(
            project,
            "execute_company_query",
            return_value=[],
        ) as execute_query:
            project.count_project({"id": 5, "role": Role.Engineer.value})

        self.assertEqual(
            execute_query.call_args_list,
            [
                call(db_query["PROJECT"]["COUNT_BY_USER"], 5),
            ],
        )


if __name__ == "__main__":
    unittest.main()
