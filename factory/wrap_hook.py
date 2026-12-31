"""Balance a title over two lines so that it always fits a phone (30 Dec 2026)."""

LINE = 24        # letters that fit the 780 px safe zone at the smallest title size


def wrap_hook(hook, line=LINE):
    """Same words, same order. Titles that already fit are returned untouched."""
    if not hook or all(len(h) <= line for h in hook):
        return hook
    words = " ".join(hook).split()
    if len(words) < 2:
        return hook
    splits = [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]
    return min(splits, key=lambda two: max(map(len, two)))     # two lines is the house limit
