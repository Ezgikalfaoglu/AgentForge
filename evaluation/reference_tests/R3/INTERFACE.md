# R3 · Bank account

File: `bank_account.py` in the project root.

`class BankAccount`:

- `BankAccount(initial_balance: float = 0)`: `ValueError` when the initial balance is negative.
- `deposit(amount: float) -> None`: adds the amount. `ValueError` when the amount is 0 or negative.
- `withdraw(amount: float) -> None`: takes the amount out. `ValueError` when the amount is 0 or negative,
  or larger than the balance; the balance does not change in that case.
- `balance` (read-only property): the current balance.
