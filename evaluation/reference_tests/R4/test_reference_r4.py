import pytest
from fastapi.testclient import TestClient

import library_api

client = TestClient(library_api.app)
BOOK = {"isbn": "9780132350884", "title": "Clean Code", "author": "Robert C. Martin"}
OTHER = {"isbn": "9780201616224", "title": "The Pragmatic Programmer", "author": "Hunt and Thomas"}


@pytest.fixture(autouse=True)
def clean():
    library_api.reset()
    yield
    library_api.reset()


def test_add_book_returns_201_and_the_book():
    r = client.post("/books", json=BOOK)
    assert r.status_code == 201
    assert {k: r.json()[k] for k in BOOK} == BOOK


def test_list_is_empty_at_start():
    r = client.get("/books")
    assert r.status_code == 200 and r.json() == []


def test_list_keeps_the_order_of_adding():
    client.post("/books", json=BOOK)
    client.post("/books", json=OTHER)
    assert [b["isbn"] for b in client.get("/books").json()] == [BOOK["isbn"], OTHER["isbn"]]


def test_find_by_isbn():
    client.post("/books", json=BOOK)
    client.post("/books", json=OTHER)
    r = client.get(f"/books/{OTHER['isbn']}")
    assert r.status_code == 200 and r.json()["title"] == OTHER["title"]


def test_find_unknown_isbn_returns_404():
    assert client.get("/books/0000000000").status_code == 404


def test_duplicate_isbn_returns_409_and_keeps_one_book():
    client.post("/books", json=BOOK)
    assert client.post("/books", json={**BOOK, "title": "Copy"}).status_code == 409
    books = client.get("/books").json()
    assert len(books) == 1 and books[0]["title"] == BOOK["title"]


@pytest.mark.parametrize("field", ["isbn", "title", "author"])
def test_missing_field_is_rejected(field):
    body = {k: v for k, v in BOOK.items() if k != field}
    assert client.post("/books", json=body).status_code == 422


@pytest.mark.parametrize("field", ["isbn", "title", "author"])
def test_empty_field_is_rejected(field):
    assert client.post("/books", json={**BOOK, field: ""}).status_code == 422
    assert client.get("/books").json() == []
