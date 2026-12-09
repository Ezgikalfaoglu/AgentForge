from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, field_validator

app = FastAPI()
_todos: list[dict] = []
_next = {"id": 1}


class NewTodo(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def not_blank(cls, v):
        if not v.strip():
            raise ValueError("empty")
        return v


def reset():
    _todos.clear()


@app.post("/todos", status_code=201)
def add(todo: NewTodo):
    item = {"id": _next["id"], "title": todo.title}
    _next["id"] += 1
    _todos.append(item)
    return item


@app.get("/todos")
def list_todos():
    return _todos


@app.delete("/todos/{todo_id}", status_code=204)
def delete(todo_id: int):
    for t in _todos:
        if t["id"] == todo_id:
            _todos.remove(t)
            return Response(status_code=204)
    raise HTTPException(404)
