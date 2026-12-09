import pytest
from fastapi.testclient import TestClient

import todo_api

client = TestClient(todo_api.app)


@pytest.fixture(autouse=True)
def clean():
    todo_api.reset()
    yield
    todo_api.reset()


def add(title):
    return client.post("/todos", json={"title": title})


def test_add_returns_201_with_id_and_title():
    r = add("buy milk")
    assert r.status_code == 201
    body = r.json()
    assert body["title"] == "buy milk" and isinstance(body["id"], int)


def test_list_is_empty_at_start():
    r = client.get("/todos")
    assert r.status_code == 200 and r.json() == []


def test_list_keeps_the_order_of_adding():
    add("a"); add("b"); add("c")
    assert [t["title"] for t in client.get("/todos").json()] == ["a", "b", "c"]


def test_ids_are_unique():
    ids = {add(f"t{i}").json()["id"] for i in range(5)}
    assert len(ids) == 5


def test_delete_removes_the_todo():
    keep, gone = add("keep").json(), add("gone").json()
    assert client.delete(f"/todos/{gone['id']}").status_code == 204
    assert [t["id"] for t in client.get("/todos").json()] == [keep["id"]]


def test_delete_unknown_id_returns_404():
    assert client.delete("/todos/999999").status_code == 404


def test_deleted_id_cannot_be_deleted_again():
    t = add("x").json()
    client.delete(f"/todos/{t['id']}")
    assert client.delete(f"/todos/{t['id']}").status_code == 404


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "   "}])
def test_missing_or_empty_title_is_rejected(body):
    assert client.post("/todos", json=body).status_code == 422
    assert client.get("/todos").json() == []
