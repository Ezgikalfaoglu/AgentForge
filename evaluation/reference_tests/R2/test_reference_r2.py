import pytest

from password_checker import check_password, is_strong


def test_strong_password_fails_no_rule():
    assert check_password("Abcdef1!") == []
    assert is_strong("Abcdef1!") is True


def test_seven_characters_is_too_short():
    assert check_password("Abcde1!") == ["length"]


def test_eight_characters_is_long_enough():
    assert "length" not in check_password("Abcdef1!")


def test_missing_digit():
    assert check_password("Abcdefg!") == ["digit"]


def test_missing_upper_case():
    assert check_password("abcdef1!") == ["upper"]


def test_missing_symbol():
    assert check_password("Abcdefg1") == ["symbol"]


def test_space_is_not_a_symbol():
    assert check_password("Abcdef 1") == ["symbol"]


def test_several_failures_in_fixed_order():
    assert check_password("abc") == ["length", "digit", "upper", "symbol"]


def test_empty_password_fails_every_rule():
    assert check_password("") == ["length", "digit", "upper", "symbol"]


@pytest.mark.parametrize("pw", ["abc", "Abcdefg1", "abcdef1!"])
def test_weak_passwords_are_not_strong(pw):
    assert is_strong(pw) is False
