# R7 · Turkish ID number (TC Kimlik No) check

File: `tc_kimlik.py` in the project root.

- `is_valid_tckn(value) -> bool`: `True` only for a valid number given as a string. Anything else
  (wrong length, a character that is not a digit, an int instead of a string, `None`) returns `False`;
  it never raises.

Rules for the digits d1 … d11:

1. Exactly 11 digits, and d1 is not 0.
2. d10 = ((d1 + d3 + d5 + d7 + d9) × 7 − (d2 + d4 + d6 + d8)) mod 10
3. d11 = (d1 + d2 + … + d10) mod 10
