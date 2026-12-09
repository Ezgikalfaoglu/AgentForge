# R2 · Password strength check

File: `password_checker.py` in the project root.

- `check_password(password: str) -> list[str]`: the names of the rules the password fails, in this order:
  `"length"`, `"digit"`, `"upper"`, `"symbol"`. An empty list means the password is strong.
- `is_strong(password: str) -> bool`: `True` when `check_password` returns an empty list.

Rules:

| Name | The password passes when it has ... |
|---|---|
| `length` | at least 8 characters |
| `digit` | at least one digit 0–9 |
| `upper` | at least one upper-case letter |
| `symbol` | at least one character that is not a letter, not a digit and not a space |
