from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()
_books: dict[str, dict] = {}


class Book(BaseModel):
    isbn: str = Field(min_length=1)
    title: str = Field(min_length=1)
    author: str = Field(min_length=1)


def reset():
    _books.clear()


@app.post("/books", status_code=201)
def add(book: Book):
    if book.isbn in _books:
        raise HTTPException(409)
    _books[book.isbn] = book.model_dump()
    return _books[book.isbn]


@app.get("/books")
def list_books():
    return list(_books.values())


@app.get("/books/{isbn}")
def find(isbn: str):
    if isbn not in _books:
        raise HTTPException(404)
    return _books[isbn]
