import pytest

from inventory import Inventory


def test_add_stock():
    inv = Inventory()
    inv.add_stock("apple", 5)
    inv.add_stock("apple", 3)
    assert inv.quantity("apple") == 8


def test_unknown_item_has_zero_quantity():
    assert Inventory().quantity("ghost") == 0


def test_remove_stock():
    inv = Inventory()
    inv.add_stock("pen", 10)
    inv.remove_stock("pen", 4)
    assert inv.quantity("pen") == 6


def test_remove_more_than_stock_is_refused_and_nothing_changes():
    inv = Inventory()
    inv.add_stock("pen", 3)
    with pytest.raises(ValueError):
        inv.remove_stock("pen", 4)
    assert inv.quantity("pen") == 3


def test_remove_unknown_item_raises_key_error():
    with pytest.raises(KeyError):
        Inventory().remove_stock("ghost", 1)


@pytest.mark.parametrize("qty", [0, -2])
def test_non_positive_quantities_are_refused(qty):
    inv = Inventory()
    inv.add_stock("pen", 5)
    with pytest.raises(ValueError):
        inv.add_stock("pen", qty)
    with pytest.raises(ValueError):
        inv.remove_stock("pen", qty)
    assert inv.quantity("pen") == 5


def test_low_stock_lists_items_below_minimum_sorted():
    inv = Inventory()
    inv.add_stock("pear", 2)
    inv.add_stock("apple", 1)
    inv.add_stock("melon", 10)
    assert inv.low_stock(5) == ["apple", "pear"]


def test_low_stock_is_strictly_below():
    inv = Inventory()
    inv.add_stock("pen", 5)
    assert inv.low_stock(5) == []


def test_item_at_zero_is_still_listed():
    inv = Inventory()
    inv.add_stock("pen", 2)
    inv.remove_stock("pen", 2)
    assert inv.low_stock(1) == ["pen"]
