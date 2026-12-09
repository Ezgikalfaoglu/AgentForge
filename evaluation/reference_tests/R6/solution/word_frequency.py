import re
from collections import Counter


def top_words(text, n):
    if n <= 0:
        return []
    words = [w.lower() for w in re.findall(r"[^\W_]+", text)]
    counts = Counter(words)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
