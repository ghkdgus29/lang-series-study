import operator
from typing import Annotated, TypedDict

import pytest


class State(TypedDict):
    log: Annotated[list, operator.add]
    last: str


def writer(name, seen=None):
    def node(state):
        if seen is not None:
            seen[name] = list(state["log"])
        return {"log": [name]}

    return node


def test_reducer_keys_accumulate_and_plain_keys_overwrite(use):
    m = use("graph", "StateGraph", "START", "END")
    graph = m.StateGraph(State)
    graph.add_node("a", lambda s: {"log": ["a"], "last": "a"})
    graph.add_node("b", lambda s: {"log": ["b"], "last": "b"})
    graph.add_edge(m.START, "a")
    graph.add_edge("a", "b")
    graph.add_edge("b", m.END)

    assert graph.compile().invoke({"log": ["시작"], "last": ""}) == {"log": ["시작", "a", "b"], "last": "b"}


def test_parallel_nodes_cannot_see_each_other(use):
    m = use("graph", "StateGraph", "START", "END")
    seen = {}
    graph = m.StateGraph(State)
    for name in ("a", "b", "join"):
        graph.add_node(name, writer(name, seen))
    for name in ("a", "b"):
        graph.add_edge(m.START, name)
        graph.add_edge(name, "join")
    graph.add_edge("join", m.END)

    result = graph.compile().invoke({"log": []})

    assert seen == {"a": [], "b": [], "join": ["a", "b"]}
    assert result["log"] == ["a", "b", "join"]


def test_parallel_writes_to_a_plain_key_are_an_error(use):
    m = use("graph", "StateGraph", "START", "InvalidUpdateError")
    graph = m.StateGraph(State)
    for name in ("a", "b"):
        graph.add_node(name, lambda s, name=name: {"last": name})
        graph.add_edge(m.START, name)

    with pytest.raises(m.InvalidUpdateError):
        graph.compile().invoke({"log": [], "last": ""})


def test_branches_of_different_length_run_the_target_twice(use):
    m = use("graph", "StateGraph", "START", "END")
    graph = m.StateGraph(State)
    for name in ("short", "long1", "long2", "target"):
        graph.add_node(name, writer(name))
    graph.add_edge(m.START, "short")
    graph.add_edge(m.START, "long1")
    graph.add_edge("long1", "long2")
    graph.add_edge("short", "target")
    graph.add_edge("long2", "target")

    assert graph.compile().invoke({"log": []})["log"].count("target") == 2


def test_conditional_edges_can_loop_and_loops_are_limited(use):
    m = use("graph", "StateGraph", "START", "END", "GraphRecursionError")

    def build(stop_at):
        graph = m.StateGraph(State)
        graph.add_node("work", writer("work"))
        graph.add_edge(m.START, "work")
        graph.add_conditional_edges("work", lambda s: m.END if len(s["log"]) >= stop_at else "work")
        return graph.compile()

    assert build(3).invoke({"log": []})["log"] == ["work"] * 3
    with pytest.raises(m.GraphRecursionError):
        build(100).invoke({"log": []}, {"recursion_limit": 5})
