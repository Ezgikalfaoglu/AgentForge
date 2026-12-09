# R4 · Book library REST API

File: `library_api.py` in the project root.

- `app`: a FastAPI application.
- `reset()`: removes every book (storage is in memory).

A book is `{"isbn": str, "title": str, "author": str}`.

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/books` | a book | `201`, the book | `422` when a field is missing or empty; `409` when a book with this ISBN exists |
| GET | `/books` | – | `200`, list of books in the order they were added | – |
| GET | `/books/{isbn}` | – | `200`, the book | `404` when there is no book with this ISBN |
