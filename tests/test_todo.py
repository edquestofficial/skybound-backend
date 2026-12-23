import sqlite3
import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException

from routes.todo import get_todos
from schemas.todo import CreateTodo, UpdateTodo
from services import todo


class TodoCrudTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.patches = [
            patch.object(todo, "create_table", self._create_table),
            patch.object(todo, "execute_insert_query", self._insert),
            patch.object(todo, "execute_company_query", self._execute),
        ]
        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.connection.close)

    def _create_table(self, query):
        self.connection.executescript(query.replace("<>", "test"))

    def _insert(self, query, *values):
        cursor = self.connection.execute(query.replace("<>", "test"), values)
        self.connection.commit()
        return cursor.lastrowid

    def _execute(self, query, *values):
        cursor = self.connection.execute(query.replace("<>", "test"), values)
        rows = [dict(row) for row in cursor.fetchall()]
        self.connection.commit()
        return rows

    def test_crud_is_scoped_to_authenticated_user(self):
        owner = {"id": 11}
        other_user = {"id": 12}

        created = todo.create_todo(
            CreateTodo(todo="Call customer", status="Pending", date=date(2026, 12, 19)),
            owner,
        )
        todo_id = created["id"]
        second_todo = todo.create_todo(
            CreateTodo(todo="Send proposal", status="Pending", date=date(2026, 12, 18)),
            owner,
        )
        self.assertEqual(len(todo.fetch_todos(owner)), 2)
        self.assertEqual(
            todo.fetch_todos(owner, date(2026, 12, 19))[0]["id"], todo_id
        )
        self.assertEqual(todo.fetch_todos(owner, todo_id=todo_id)[0]["id"], todo_id)
        self.assertEqual(todo.fetch_todos(other_user), [])

        with self.assertRaises(HTTPException) as error:
            todo.update_todo(todo_id, UpdateTodo(status="Done"), other_user)
        self.assertEqual(error.exception.status_code, 404)

        todo.update_todo(todo_id, UpdateTodo(status="Done"), owner)
        self.assertEqual(todo.fetch_todos(owner)[0]["status"], "Done")

        with self.assertRaises(HTTPException):
            todo.delete_todo(todo_id, other_user)
        todo.delete_todo(todo_id, owner)
        self.assertEqual(len(todo.fetch_todos(owner)), 1)
        todo.delete_todo(second_todo["id"], owner)
        self.assertEqual(todo.fetch_todos(owner), [])

    def test_get_route_passes_filters_to_service_by_name(self):
        entry_date = date(2026, 12, 19)
        userinfo = {"id": 11}
        with patch("routes.todo.fetch_todos", return_value=[]) as fetch:
            get_todos(todo_id=7, entry_date=entry_date, userinfo=userinfo)

        fetch.assert_called_once_with(
            userinfo, todo_date=entry_date, todo_id=7
        )


if __name__ == "__main__":
    unittest.main()