"""Tree and linked-list helpers mirrored by the in-browser runners (frontend/src/coding/harness)."""

from collections import deque
from typing import Any


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val, self.left, self.right = val, left, right


class ListNode:
    def __init__(self, val=0, next=None):  # noqa: A002 - conventional field name
        self.val, self.next = val, next


def build_tree(values: list[Any]) -> TreeNode | None:
    """Level-order list with None for missing children, e.g. [3, 9, 20, None, None, 15, 7]."""
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0])
    queue, index = deque([root]), 1
    while queue and index < len(values):
        node = queue.popleft()
        for side in ("left", "right"):
            if index < len(values) and values[index] is not None:
                child = TreeNode(values[index])
                setattr(node, side, child)
                queue.append(child)
            index += 1
    return root


def tree_to_list(root: TreeNode | None) -> list[Any]:
    result: list[Any] = []
    queue = deque([root])
    while queue:
        node = queue.popleft()
        if node is None:
            result.append(None)
            continue
        result.append(node.val)
        queue.extend((node.left, node.right))
    while result and result[-1] is None:
        result.pop()
    return result


def build_list(values: list[Any]) -> ListNode | None:
    dummy = tail = ListNode(0)
    for value in values:
        tail.next = tail = ListNode(value)
    return dummy.next


def list_to_values(head: ListNode | None, limit: int = 100_000) -> list[Any]:
    values: list[Any] = []
    while head is not None and len(values) < limit:
        values.append(head.val)
        head = head.next
    return values


def build_arg(value: Any, kind: str) -> Any:
    if kind == "tree":
        return build_tree(value)
    if kind == "linked_list":
        return build_list(value)
    if kind == "linked_lists":
        return [build_list(item) for item in value]
    return value


def serialize(value: Any, kind: str) -> Any:
    if kind == "tree":
        return tree_to_list(value)
    if kind == "linked_list":
        return list_to_values(value)
    if isinstance(value, tuple):
        return list(value)
    return value


def _sort_key(value: Any) -> str:
    import json
    return json.dumps(value, sort_keys=True)


def matches(actual: Any, expected: Any, compare: str) -> bool:
    """Same rules as frontend/src/coding/compare.ts."""
    if compare == "float":
        try:
            return abs(float(actual) - float(expected)) <= 1e-6
        except (TypeError, ValueError):
            return False
    if compare == "sorted":
        if not isinstance(actual, list):
            return False
        return sorted(actual, key=_sort_key) == sorted(expected, key=_sort_key)
    if compare == "sorted_nested":
        if not isinstance(actual, list) or not all(isinstance(item, list) for item in actual):
            return False
        normalize = lambda rows: sorted((sorted(row, key=_sort_key) for row in rows), key=_sort_key)  # noqa: E731
        return normalize(actual) == normalize(expected)
    if isinstance(expected, bool) or isinstance(actual, bool):
        return actual is expected
    return actual == expected
