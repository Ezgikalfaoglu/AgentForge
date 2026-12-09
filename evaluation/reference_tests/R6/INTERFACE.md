# R6 · Word frequency

File: `word_frequency.py` in the project root.

- `top_words(text: str, n: int) -> list[tuple[str, int]]`: the `n` most frequent words with their counts.

Rules:

- A word is a run of letters or digits; every other character separates words.
- Counting ignores case; the returned words are lower case.
- Order: higher count first; equal counts in alphabetical order.
- `n` larger than the number of different words returns all of them; `n` of 0 or less returns `[]`.
