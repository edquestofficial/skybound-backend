from fastapi import HTTPException

from core.config import db_query
from database import create_table, execute_company_query, execute_insert_query


def _ensure_todo_table():
    create_table(db_query["TODO"]["CREATE"])


def create_todo(todo, userinfo):
    _ensure_todo_table()
    todo_id = execute_insert_query(
        db_query["TODO"]["INSERT"],
        todo.todo,
        todo.status,
        todo.date.isoformat(),
        userinfo["id"],
    )
    return {"id": todo_id}


def fetch_todos(userinfo, todo_date=None, todo_id=None):
    _ensure_todo_table()
    return execute_company_query(
        db_query["TODO"]["SELECT_ALL"],
        userinfo["id"],
        todo_date.isoformat() if todo_date is not None else None,
        todo_date.isoformat() if todo_date is not None else None,
        todo_id,
        todo_id,
    )


def update_todo(todo_id, todo, userinfo):
    _ensure_todo_table()
    user_id = userinfo["id"]
    if not execute_company_query(
        db_query["TODO"]["SELECT_BY_ID"], todo_id, user_id
    ):
        raise HTTPException(status_code=404, detail="ToDo not found")

    execute_company_query(
        db_query["TODO"]["UPDATE"],
        todo.todo,
        todo.status,
        todo.date.isoformat() if todo.date is not None else None,
        todo_id,
        user_id,
    )
    return {"id": todo_id}


def delete_todo(todo_id, userinfo):
    _ensure_todo_table()
    user_id = userinfo["id"]
    if not execute_company_query(
        db_query["TODO"]["SELECT_BY_ID"], todo_id, user_id
    ):
        raise HTTPException(status_code=404, detail="ToDo not found")

    execute_company_query(db_query["TODO"]["DELETE"], todo_id, user_id)
    return {"id": todo_id}