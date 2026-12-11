# R5 · Shopping cart

File: `shopping_cart.py` in the project root.

`class ShoppingCart`:

- `add_item(name: str, price: float, quantity: int = 1) -> None`: adds an item. Adding a name that is already
  in the cart adds to its quantity (the price stays the first one). `ValueError` when the price is negative
  or the quantity is less than 1.
- `remove_item(name: str) -> None`: removes the item completely. `KeyError` when it is not in the cart.
- `total(discount_code: str | None = None) -> float`: sum of price × quantity, rounded to 2 decimals.
  Discount codes: `"SAVE10"` = 10 % off, `"SAVE20"` = 20 % off. `ValueError` for any other code.
