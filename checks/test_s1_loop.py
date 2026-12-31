from langchain.messages import AIMessage, HumanMessage
from langchain.tools import tool


@tool
def add(a: int, b: int) -> int:
    """두 수를 더한다."""
    return a + b


def test_runs_tools_until_the_model_stops(use, scripted, calls):
    m = use("agent", "create_agent")
    model = scripted(calls(("add", {"a": 1, "b": 2})), calls(("add", {"a": 3, "b": 4})), AIMessage("끝"))

    result = m.create_agent(model, [add]).invoke({"messages": [HumanMessage("더해줘")]})

    assert [x.type for x in result["messages"]] == ["human", "ai", "tool", "ai", "tool", "ai"]
    assert [x.content for x in result["messages"] if x.type == "tool"] == ["3", "7"]
    assert len(model.seen) == 3


def test_every_tool_call_gets_its_own_answer(use, scripted, calls):
    m = use("agent", "create_agent")
    model = scripted(calls(("add", {"a": 1, "b": 1}), ("add", {"a": 2, "b": 2})), AIMessage("끝"))

    result = m.create_agent(model, [add]).invoke({"messages": [HumanMessage("둘 다")]})

    answers = {x.tool_call_id: x.content for x in result["messages"] if x.type == "tool"}
    assert answers == {"t0": "2", "t1": "4"}
