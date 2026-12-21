"""One rule per drift category. Reasons are plain SQL, never parser internals."""


def listing(items) -> str:
    items = [str(i) for i in items]
    if not items:
        return "none"
    return "; ".join(f"`{i}`" for i in items)


def sides(left, right) -> str:
    only_left = [i for i in left if i not in right]
    only_right = [i for i in right if i not in left]
    parts = []
    if only_left:
        parts.append(f"only the first has {listing(only_left)}")
    if only_right:
        parts.append(f"only the second has {listing(only_right)}")
    return " and ".join(parts) or "they differ"
