# R8 · Inventory

File: `inventory.py` in the project root.

`class Inventory`:

- `add_stock(item: str, quantity: int) -> None`: adds to the item's stock (a new item starts at 0).
  `ValueError` when the quantity is 0 or negative.
- `remove_stock(item: str, quantity: int) -> None`: takes stock out. `KeyError` for an item that was never
  added; `ValueError` when the quantity is 0 or negative or larger than the stock. Nothing changes on an error.
- `quantity(item: str) -> int`: the stock of the item, 0 for an unknown item.
- `low_stock(minimum: int) -> list[str]`: names of the known items whose stock is below `minimum`
  (strictly less), in alphabetical order. An item whose stock went down to 0 is still known.
