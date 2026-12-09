class Inventory:
    def __init__(self):
        self._stock: dict[str, int] = {}

    def add_stock(self, item, quantity):
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self._stock[item] = self._stock.get(item, 0) + quantity

    def remove_stock(self, item, quantity):
        if item not in self._stock:
            raise KeyError(item)
        if quantity <= 0 or quantity > self._stock[item]:
            raise ValueError("bad quantity")
        self._stock[item] -= quantity

    def quantity(self, item):
        return self._stock.get(item, 0)

    def low_stock(self, minimum):
        return sorted(name for name, q in self._stock.items() if q < minimum)
