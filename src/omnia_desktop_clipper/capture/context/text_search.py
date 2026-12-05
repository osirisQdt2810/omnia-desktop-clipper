"""Find the accessibility node whose text CONTAINS the selection — a pure, bounded graph search.

Both platform backends (macOS Accessibility, Windows UI Automation) hand this their own
``value_of``/``children_of`` accessors and share the traversal, its node budget and its
breadth-first guarantee, so neither can drift from the other in how far it looks or which node
it prefers.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Optional

# Search bounds. Kept small deliberately: every real hit measured so far was within 3 nodes, and
# an unbounded walk of a big app's AX tree would stall the "+" overlay.
MAX_NODES = 600
MAX_DEPTH = 12
MAX_CHILDREN = 60
MAX_ANCESTOR_HOPS = 3


def find_text_containing(
    roots: Iterable[Any],
    selection: str,
    value_of: Callable[[Any], Optional[str]],
    children_of: Callable[[Any], list],
    *,
    max_nodes: int = MAX_NODES,
    max_depth: int = MAX_DEPTH,
    max_children: int = MAX_CHILDREN,
) -> str:
    """Breadth-first search ``roots`` for a node whose text CONTAINS ``selection``.

    Pure graph search over injected accessors, so it unit-tests without any AX session. Roots are
    tried in order (focused element first, then its ancestors, then the window) and the node
    budget is shared across all of them, bounding the total work regardless of how many roots the
    caller supplies.

    Breadth-first matters: it returns the SHALLOWEST — i.e. tightest — container holding the
    selection, rather than a deep fragment or the whole document.

    Args:
        roots: Candidate subtree roots, most-likely first.
        selection: The captured text that the wanted node must contain.
        value_of: Returns a node's text value (or ``None``).
        children_of: Returns a node's children.
        max_nodes: Total node budget across all roots.
        max_depth: Deepest level to descend from each root.
        max_children: Per-node cap on children enqueued (guards pathological containers).

    Returns:
        The containing node's text, or ``""`` if nothing matched within the budget.
    """
    if not selection:
        return ""
    visited = 0
    for root in roots:
        if root is None or visited >= max_nodes:
            continue
        queue: list[tuple[Any, int]] = [(root, 0)]
        while queue and visited < max_nodes:
            node, depth = queue.pop(0)
            visited += 1
            value = value_of(node)
            # Strictly longer: a node holding ONLY the selection adds no context.
            if (
                isinstance(value, str)
                and len(value) > len(selection)
                and selection in value
            ):
                return value
            if depth < max_depth:
                children = children_of(node) or []
                queue.extend((child, depth + 1) for child in children[:max_children])
    return ""
