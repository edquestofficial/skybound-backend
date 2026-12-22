from datetime import date as Date

from fastapi import APIRouter, Depends, Query

from core.role import Role
from models.response import Response
from schemas.todo import CreateTodo, UpdateTodo
from services.todo import create_todo, delete_todo, fetch_todos, update_todo
from utility.auth import role_required


todo_router = APIRouter()
_TODO_ROLES = [
    Role.SuperAdmin,
    Role.Admin,
    Role.Sales,
    Role.Engineer,
    Role.SalesHead,
    Role.EngineerHead,
    Role.Customer,
    Role.HR,
]


@todo_router.get("/")
def get_todos(
    todo_id: int | None = Query(default=None, gt=0, alias="id"),
    entry_date: Date | None = Query(default=None, alias="date"),
    userinfo=Depends(role_required(_TODO_ROLES)),
):
    result = fetch_todos(userinfo, todo_date=entry_date, todo_id=todo_id)
    return Response(
        status=True,
        code=200,
        message="ToDos fetched successfully",
        data=result,
    )


@todo_router.post("/")
def add_todo(todo: CreateTodo, userinfo=Depends(role_required(_TODO_ROLES))):
    result = create_todo(todo, userinfo)
    return Response(
        status=True,
        code=200,
        message="ToDo saved successfully",
        data=result,
    )


@todo_router.patch("/{todo_id}")
def edit_todo(
    todo_id: int,
    todo: UpdateTodo,
    userinfo=Depends(role_required(_TODO_ROLES)),
):
    result = update_todo(todo_id, todo, userinfo)
    return Response(
        status=True,
        code=200,
        message="ToDo updated successfully",
        data=result,
    )


@todo_router.delete("/{todo_id}")
def remove_todo(todo_id: int, userinfo=Depends(role_required(_TODO_ROLES))):
    result = delete_todo(todo_id, userinfo)
    return Response(
        status=True,
        code=200,
        message="ToDo deleted successfully",
        data=result,
    )