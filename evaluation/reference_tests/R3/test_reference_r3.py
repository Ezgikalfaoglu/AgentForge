import pytest

from bank_account import BankAccount


def test_new_account_starts_at_zero():
    assert BankAccount().balance == 0


def test_initial_balance():
    assert BankAccount(50).balance == 50


def test_negative_initial_balance_is_refused():
    with pytest.raises(ValueError):
        BankAccount(-1)


def test_deposit_adds():
    a = BankAccount()
    a.deposit(30)
    a.deposit(12.5)
    assert a.balance == pytest.approx(42.5)


def test_withdraw_takes_out():
    a = BankAccount(100)
    a.withdraw(40)
    assert a.balance == 60


def test_withdraw_whole_balance_is_allowed():
    a = BankAccount(25)
    a.withdraw(25)
    assert a.balance == 0


def test_overdraft_is_refused_and_balance_unchanged():
    a = BankAccount(10)
    with pytest.raises(ValueError):
        a.withdraw(10.01)
    assert a.balance == 10


@pytest.mark.parametrize("amount", [0, -5])
def test_non_positive_deposit_is_refused(amount):
    a = BankAccount(10)
    with pytest.raises(ValueError):
        a.deposit(amount)
    assert a.balance == 10


@pytest.mark.parametrize("amount", [0, -5])
def test_non_positive_withdraw_is_refused(amount):
    a = BankAccount(10)
    with pytest.raises(ValueError):
        a.withdraw(amount)
    assert a.balance == 10


def test_balance_cannot_be_set_directly():
    a = BankAccount(10)
    with pytest.raises(AttributeError):
        a.balance = 1000
