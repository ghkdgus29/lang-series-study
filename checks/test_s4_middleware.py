from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain.tools import tool


def test_first_middleware_is_the_outermost_layer(use, scripted, calls):
    m = use("agent", "create_agent", "wrap_tool_call")
    log = []

    @tool
    def work() -> str:
        """일한다."""
        log.append("도구")
        return "ok"

    @m.wrap_tool_call
    def outer(request, handler):
        log.append("바깥 시작")
        result = handler(request)
        log.append("바깥 끝")
        return result

    @m.wrap_tool_call
    def inner(request, handler):
        log.append("안쪽 시작")
        result = handler(request)
        log.append("안쪽 끝")
        return result

    agent = m.create_agent(scripted(calls(("work", {})), AIMessage("끝")), [work], middleware=[outer, inner])
    agent.invoke({"messages": [HumanMessage("일해")]})

    assert log == ["바깥 시작", "안쪽 시작", "도구", "안쪽 끝", "바깥 끝"]


def test_middleware_can_block_a_tool(use, scripted, calls):
    m = use("agent", "create_agent", "wrap_tool_call")
    ran = []

    @tool
    def delete(path: str) -> str:
        """지운다."""
        ran.append(path)
        return "deleted"

    @m.wrap_tool_call
    def block(request, handler):
        return ToolMessage("거절됨", tool_call_id=request.tool_call["id"], status="error")

    agent = m.create_agent(scripted(calls(("delete", {"path": "/"})), AIMessage("끝")), [delete], middleware=[block])
    result = agent.invoke({"messages": [HumanMessage("지워")]})

    assert ran == []
    assert result["messages"][2].content == "거절됨"


def test_before_model_can_add_messages_every_turn(use, scripted, calls):
    m = use("agent", "create_agent", "before_model")

    @tool
    def work() -> str:
        """일한다."""
        return "ok"

    @m.before_model
    def remind(state, runtime):
        return {"messages": [HumanMessage("규칙을 지켜")]}

    model = scripted(calls(("work", {})), AIMessage("끝"))
    m.create_agent(model, [work], middleware=[remind]).invoke({"messages": [HumanMessage("일해")]})

    assert [sum(x.content == "규칙을 지켜" for x in seen) for seen in model.seen] == [1, 2]
