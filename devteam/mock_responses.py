"""Fixed answers used by MockLLM (LLM_PROVIDER=mock).

They always describe the demo request: a to-do list REST API with add, list and delete.
"""
from __future__ import annotations

import json

REQUIREMENTS = {
    "summary": "A small REST API to add, list and delete to-do items, with unit tests.",
    "stories": [
        {"id": "US-1", "story": "As a user, I want to add a to-do item with a title, so that I can remember a task.",
         "acceptance_criteria": ["POST /todos with a title returns 201 and the new item", "A new item is not done"]},
        {"id": "US-2", "story": "As a user, I want to see all my to-do items, so that I know what is left.",
         "acceptance_criteria": ["GET /todos returns all items", "The list is empty at the start"]},
        {"id": "US-3", "story": "As a user, I want to delete an item, so that my list stays clean.",
         "acceptance_criteria": ["DELETE /todos/{id} returns 204 and removes the item"]},
        {"id": "US-4", "story": "As a user, I want a clear error when I delete an item that does not exist.",
         "acceptance_criteria": ["DELETE /todos/{id} for an unknown id returns 404"]},
        {"id": "US-5", "story": "As a user, I want empty titles to be rejected, so that the list has no blank items.",
         "acceptance_criteria": ["POST /todos with an empty title returns 422"]},
    ],
}

DESIGN = {
    "components": ["FastAPI app with three endpoints", "In-memory storage", "Pydantic models"],
    "files": [
        {"path": "models.py", "purpose": "Pydantic models TodoCreate and Todo"},
        {"path": "storage.py", "purpose": "In-memory store with add, list_all, delete and reset"},
        {"path": "todo_api.py", "purpose": "FastAPI app: POST /todos, GET /todos, DELETE /todos/{id}"},
        {"path": "tests/test_todo_api.py", "purpose": "Unit tests written by the QA agent"},
    ],
    "interfaces": [
        "POST /todos {title} -> 201 Todo",
        "GET /todos -> 200 list[Todo]",
        "DELETE /todos/{todo_id} -> 204, or 404 if unknown",
        "storage.reset() clears all items (used by tests)",
    ],
    "notes": "Keep the state in memory; no database is needed for this request.",
}

_MODELS_BUGGY = '''from pydantic import BaseModel


class TodoCreate(BaseModel):
    title: str


class Todo(BaseModel):
    id: int
    title: str
    done: bool = False
'''

_MODELS_FIXED = '''from pydantic import BaseModel, Field


class TodoCreate(BaseModel):
    title: str = Field(min_length=1)


class Todo(BaseModel):
    id: int
    title: str
    done: bool = False
'''

_STORAGE = '''from models import Todo

_items: dict[int, Todo] = {}
_next_id = 1


def reset() -> None:
    global _next_id
    _items.clear()
    _next_id = 1


def add(title: str) -> Todo:
    global _next_id
    todo = Todo(id=_next_id, title=title)
    _items[todo.id] = todo
    _next_id += 1
    return todo


def list_all() -> list[Todo]:
    return list(_items.values())


def delete(todo_id: int) -> bool:
    return _items.pop(todo_id, None) is not None
'''

_API_BUGGY = '''from fastapi import FastAPI

import storage
from models import Todo, TodoCreate

app = FastAPI(title="To-do API")


@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(item: TodoCreate) -> Todo:
    return storage.add(item.title)


@app.get("/todos", response_model=list[Todo])
def list_todos() -> list[Todo]:
    return storage.list_all()


@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int) -> None:
    storage.delete(todo_id)
'''

_API_FIXED = '''from fastapi import FastAPI, HTTPException

import storage
from models import Todo, TodoCreate

app = FastAPI(title="To-do API")


@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(item: TodoCreate) -> Todo:
    return storage.add(item.title)


@app.get("/todos", response_model=list[Todo])
def list_todos() -> list[Todo]:
    return storage.list_all()


@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int) -> None:
    if not storage.delete(todo_id):
        raise HTTPException(status_code=404, detail="Todo not found")
'''

_TESTS = '''import pytest
from fastapi.testclient import TestClient

import storage
from todo_api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_store():
    storage.reset()
    yield


def test_add_returns_201_and_item():
    r = client.post("/todos", json={"title": "Buy milk"})
    assert r.status_code == 201
    assert r.json()["title"] == "Buy milk"
    assert r.json()["done"] is False


def test_list_is_empty_at_start():
    assert client.get("/todos").json() == []


def test_list_returns_added_items():
    client.post("/todos", json={"title": "A"})
    client.post("/todos", json={"title": "B"})
    titles = [t["title"] for t in client.get("/todos").json()]
    assert titles == ["A", "B"]


def test_delete_removes_item():
    todo_id = client.post("/todos", json={"title": "A"}).json()["id"]
    assert client.delete(f"/todos/{todo_id}").status_code == 204
    assert client.get("/todos").json() == []


def test_delete_unknown_id_returns_404():
    assert client.delete("/todos/999").status_code == 404


def test_empty_title_is_rejected():
    assert client.post("/todos", json={"title": ""}).status_code == 422
'''


def _bundle(files: dict[str, str], notes: str) -> dict:
    return {"files": [{"path": p, "content": c} for p, c in files.items()], "notes": notes}


def answer(agent: str, user: str) -> str:
    if agent == "analyst":
        data = REQUIREMENTS
    elif agent == "architect":
        data = DESIGN
    elif agent == "developer":
        if "FAILED TESTS" in user:
            data = _bundle({"models.py": _MODELS_FIXED, "storage.py": _STORAGE, "todo_api.py": _API_FIXED},
                           "Added title validation and a 404 for unknown ids.")
        else:
            data = _bundle({"models.py": _MODELS_BUGGY, "storage.py": _STORAGE, "todo_api.py": _API_BUGGY},
                           "First version of the API.")
    elif agent == "qa_tests":
        data = _bundle({"tests/test_todo_api.py": _TESTS}, "One test per acceptance criterion.")
    elif agent == "qa_review":
        data = {"verdict": "approve", "comments": [
            "All acceptance criteria are covered by tests and the tests pass.",
            "State is in memory only; a real product would need a database.",
            "Consider trimming spaces so a title like '   ' is also rejected.",
        ]}
    else:
        raise ValueError(f"MockLLM has no answer for agent '{agent}'")
    return json.dumps(data)
