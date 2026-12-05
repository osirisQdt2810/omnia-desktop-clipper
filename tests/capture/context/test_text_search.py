"""Tests for ``find_text_containing``: the bounded breadth-first search both AX backends share."""

from __future__ import annotations

from omnia_desktop_clipper.capture.context import (
    find_text_containing,
)


class _Node:
    """A fake AX node: a text value plus children (mirrors the real AXValue/AXChildren pair)."""

    def __init__(self, value=None, children=None):
        self.value = value
        self.children = children or []


def _value_of(node):
    return node.value


def _children_of(node):
    return node.children


class TestFindTextContaining:
    """The BFS that locates the node actually holding the selection (see module docstring)."""

    def test_finds_value_on_the_focused_node_itself(self):
        # TextEdit shape: the focused text area carries the whole text.
        focused = _Node("The boy plunged in anyway. He loved it.")
        assert (
            find_text_containing([focused], "plunged", _value_of, _children_of)
            == "The boy plunged in anyway. He loved it."
        )

    def test_finds_text_in_a_descendant_when_focused_value_is_empty(self):
        # Chrome shape: focused AXWebArea has an EMPTY value; the text is a static-text child.
        para = _Node("The water was cold, but the boy plunged in anyway.")
        web_area = _Node("", [_Node(""), _Node("", [para])])
        assert (
            find_text_containing([web_area], "plunged", _value_of, _children_of)
            == para.value
        )

    def test_prefers_the_shallowest_container(self):
        # Breadth-first: the tightest enclosing block wins over a deeper fragment.
        shallow = _Node("a plunged b")
        deep = _Node("", [_Node("", [_Node("xx plunged yy zz")])])
        root = _Node("", [shallow, deep])
        assert (
            find_text_containing([root], "plunged", _value_of, _children_of)
            == "a plunged b"
        )

    def test_ignores_a_node_holding_only_the_selection(self):
        # A node whose value IS the selection adds no context; keep searching.
        only = _Node("plunged")
        real = _Node("the boy plunged in")
        root = _Node("", [only, real])
        assert (
            find_text_containing([root], "plunged", _value_of, _children_of)
            == "the boy plunged in"
        )

    def test_falls_through_roots_in_order(self):
        empty = _Node("", [])
        window = _Node("", [_Node("he plunged in")])
        assert (
            find_text_containing([empty, window], "plunged", _value_of, _children_of)
            == "he plunged in"
        )

    def test_returns_empty_when_nothing_matches(self):
        assert (
            find_text_containing(
                [_Node("nothing here")], "plunged", _value_of, _children_of
            )
            == ""
        )

    def test_empty_selection_returns_empty(self):
        assert find_text_containing([_Node("x")], "", _value_of, _children_of) == ""

    def test_node_budget_is_shared_across_roots_and_bounded(self):
        # A pathological tree must not be walked forever: the budget caps total visits.
        visits = []

        def counting_value(node):
            visits.append(node)
            return node.value

        deep = _Node("")
        cursor = deep
        for _ in range(50):
            child = _Node("")
            cursor.children = [child]
            cursor = child
        cursor.value = "the boy plunged in"  # beyond the depth limit
        assert (
            find_text_containing(
                [deep], "plunged", counting_value, _children_of, max_nodes=10
            )
            == ""
        )
        assert len(visits) <= 10

    def test_depth_limit_stops_descent(self):
        deep = _Node("", [_Node("", [_Node("the boy plunged in")])])
        assert (
            find_text_containing(
                [deep], "plunged", _value_of, _children_of, max_depth=1
            )
            == ""
        )
