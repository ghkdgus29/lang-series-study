from dataclasses import dataclass

import pytest
from langchain.messages import AIMessage, HumanMessage


@dataclass
class Ctx:
    root: str


def make_tools(m):
    ToolRuntime = m.ToolRuntime

    @m.tool
    def where(name: str, runtime: ToolRuntime) -> str:
        """파일의 전체 경로를 알려준다."""
        return f"{runtime.context.root}/{name}"

    @m.tool
    def broken(name: str) -> str:
        """항상 실패한다."""
        raise ValueError("고장")

    return where, broken


def test_schema_comes_from_the_function_and_hides_runtime(use):
    where, _ = make_tools(use("agent", "tool", "ToolRuntime"))
    assert where.name == "where"
    assert "전체 경로" in where.description
    assert {name: spec["type"] for name, spec in where.args.items()} == {"name": "string"}


def test_context_reaches_the_tool_but_not_the_model(use, scripted, calls):
    m = use("agent", "create_agent", "tool", "ToolRuntime")
    where, _ = make_tools(m)
    model = scripted(calls(("where", {"name": "a.py"})), AIMessage("끝"))

    agent = m.create_agent(model, [where], context_schema=Ctx)
    result = agent.invoke({"messages": [HumanMessage("어디?")]}, context=Ctx(root="/work"))

    assert result["messages"][2].content == "/work/a.py"


def test_bad_arguments_go_back_to_the_model(use, scripted, calls):
    m = use("agent", "create_agent", "tool", "ToolRuntime")
    where, _ = make_tools(m)
    model = scripted(calls(("where", {"nmae": "a.py"})), AIMessage("끝"))

    result = m.create_agent(model, [where]).invoke({"messages": [HumanMessage("어디?")]})

    assert result["messages"][2].status == "error"


def test_errors_inside_a_tool_stop_the_agent(use, scripted, calls):
    m = use("agent", "create_agent", "tool", "ToolRuntime")
    _, broken = make_tools(m)
    model = scripted(calls(("broken", {"name": "x"})), AIMessage("끝"))

    with pytest.raises(ValueError):
        m.create_agent(model, [broken]).invoke({"messages": [HumanMessage("해봐")]})
