import pytest

from tc_kimlik import is_valid_tckn

# Made-up numbers that follow the checksum rule (they belong to no one).
VALID = ["10000000146", "12345678950", "98765432150", "55555555550"]


@pytest.mark.parametrize("number", VALID)
def test_valid_numbers(number):
    assert is_valid_tckn(number) is True


def test_wrong_tenth_digit():
    assert is_valid_tckn("10000000156") is False


def test_wrong_eleventh_digit():
    assert is_valid_tckn("10000000147") is False


def test_first_digit_zero_is_invalid():
    assert is_valid_tckn("01234567890") is False


@pytest.mark.parametrize("value", ["1000000014", "100000001460", ""])
def test_wrong_length(value):
    assert is_valid_tckn(value) is False


@pytest.mark.parametrize("value", ["1000000014a", "10000 00146", "-1000000014"])
def test_non_digit_characters(value):
    assert is_valid_tckn(value) is False


@pytest.mark.parametrize("value", [10000000146, None, 3.14])
def test_non_string_input_returns_false(value):
    assert is_valid_tckn(value) is False
