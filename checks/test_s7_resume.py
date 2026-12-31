import operator
from typing import Annotated, TypedDict

import pytest

CONFIG = {"configurable": {"thread_id": "1"}}


class State(TypedDict):
    log: Annotated[list, operator.add]


def line(m, nodes):
    graph = m.StateGraph(State)
    names = list(nodes)
    for name, node in nodes.items():
        graph.add_node(name, node)
    for before, after in zip([m.START, *names], [*names, m.END]):
        graph.add_edge(before, after)
    return graph


def test_interrupt_pauses_and_reruns_the_node_from_the_top(use, tmp_path):
    m = use("graph", "StateGraph", "START", "END", "SqliteSaver", "interrupt", "Command")
    ran = []

    def approve(state):
        ran.append("앞")
        answer = m.interrupt({"question": "진행할까요?"})
        ran.append("뒤")
        return {"log": [answer]}

    with m.SqliteSaver.from_conn_string(str(tmp_path / "db")) as saver:
        app = line(m, {"approve": approve}).compile(checkpointer=saver)
        paused = app.invoke({"log": []}, CONFIG)
        assert paused["__interrupt__"][0].value == {"question": "진행할까요?"}
        assert app.invoke(m.Command(resume="네"), CONFIG)["log"] == ["네"]

    assert ran == ["앞", "앞", "뒤"]


def test_two_interrupts_in_one_node_are_matched_by_order(use, tmp_path):
    m = use("graph", "StateGraph", "START", "END", "SqliteSaver", "interrupt", "Command")

    def ask(state):
        return {"log": [m.interrupt("이름?"), m.interrupt("나이?")]}

    with m.SqliteSaver.from_conn_string(str(tmp_path / "db")) as saver:
        app = line(m, {"ask": ask}).compile(checkpointer=saver)
        app.invoke({"log": []}, CONFIG)
        assert app.invoke(m.Command(resume="현"), CONFIG)["__interrupt__"][0].value == "나이?"
        assert app.invoke(m.Command(resume="30"), CONFIG)["log"] == ["현", "30"]


def test_a_new_process_continues_from_the_failed_node(use, tmp_path):
    m = use("graph", "StateGraph", "START", "END", "SqliteSaver")
    ran = []

    def build(broken, saver):
        def test(state):
            ran.append("test")
            if broken:
                raise RuntimeError("꺼짐")
            return {"log": ["test"]}

        def code(state):
            ran.append("code")
            return {"log": ["code"]}

        return line(m, {"code": code, "test": test}).compile(checkpointer=saver)

    path = str(tmp_path / "db")
    with m.SqliteSaver.from_conn_string(path) as saver, pytest.raises(RuntimeError):
        build(True, saver).invoke({"log": []}, CONFIG)
    with m.SqliteSaver.from_conn_string(path) as saver:  # 파일만 같고 객체는 모두 새것
        result = build(False, saver).invoke(None, CONFIG)

    assert result["log"] == ["code", "test"]
    assert ran == ["code", "test", "test"]
