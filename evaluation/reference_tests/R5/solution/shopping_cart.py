CODES = {"SAVE10": 0.10, "SAVE20": 0.20}


class ShoppingCart:
    def __init__(self):
        self._items: dict[str, list] = {}

    def add_item(self, name, price, quantity=1):
        if price < 0 or quantity < 1:
            raise ValueError("bad item")
        if name in self._items:
            self._items[name][1] += quantity
        else:
            self._items[name] = [price, quantity]

    def remove_item(self, name):
        del self._items[name]

    def total(self, discount_code=None):
        s = sum(p * q for p, q in self._items.values())
        if discount_code is not None:
            if discount_code not in CODES:
                raise ValueError("unknown code")
            s *= 1 - CODES[discount_code]
        return round(s, 2)
