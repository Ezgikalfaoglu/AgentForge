# R1 · To-do list REST API

File: `todo_api.py` in the project root.

- `app`: a FastAPI application.
- `reset()`: removes every to-do (storage is in memory).

Endpoints:

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/todos` | `{"title": str}` | `201`, `{"id": int, "title": str}` | `422` when the title is missing, empty or only spaces |
| GET | `/todos` | – | `200`, list of to-dos in the order they were added | – |
| DELETE | `/todos/{id}` | – | `204` | `404` when there is no to-do with this id |

Every to-do gets a new id; ids are never reused.
