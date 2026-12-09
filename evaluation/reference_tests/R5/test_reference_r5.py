import pytest

from shopping_cart import ShoppingCart


def test_empty_cart_total_is_zero():
    assert ShoppingCart().total() == 0


def test_total_is_price_times_quantity():
    c = ShoppingCart()
    c.add_item("pen", 1.5, 4)
    c.add_item("book", 12.0)
    assert c.total() == pytest.approx(18.0)


def test_adding_same_item_adds_quantity():
    c = ShoppingCart()
    c.add_item("pen", 2.0)
    c.add_item("pen", 2.0, 2)
    assert c.total() == pytest.approx(6.0)


def test_remove_item():
    c = ShoppingCart()
    c.add_item("pen", 2.0, 3)
    c.add_item("book", 10.0)
    c.remove_item("pen")
    assert c.total() == pytest.approx(10.0)


def test_remove_unknown_item_raises_key_error():
    with pytest.raises(KeyError):
        ShoppingCart().remove_item("ghost")


@pytest.mark.parametrize("code, expected", [("SAVE10", 90.0), ("SAVE20", 80.0)])
def test_discount_codes(code, expected):
    c = ShoppingCart()
    c.add_item("thing", 50.0, 2)
    assert c.total(code) == pytest.approx(expected)


def test_unknown_discount_code_is_refused():
    c = ShoppingCart()
    c.add_item("thing", 10.0)
    with pytest.raises(ValueError):
        c.total("FREE100")


def test_total_is_rounded_to_two_decimals():
    c = ShoppingCart()
    c.add_item("a", 0.1, 3)
    c.add_item("b", 9.99)
    assert c.total("SAVE10") == pytest.approx(9.26)


def test_negative_price_is_refused():
    with pytest.raises(ValueError):
        ShoppingCart().add_item("bad", -1.0)


def test_zero_quantity_is_refused():
    with pytest.raises(ValueError):
        ShoppingCart().add_item("bad", 1.0, 0)
