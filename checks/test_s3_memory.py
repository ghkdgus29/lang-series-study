from langchain.messages import AIMessage, HumanMessage
from langchain.tools import tool


@tool
def ping() -> str:
    """pong을 돌려준다."""
    return "pong"


def thread(name):
    return {"configurable": {"thread_id": name}}


def test_same_thread_continues_and_other_threads_do_not(use, scripted):
    m = use("agent", "create_agent", "InMemorySaver")
    model = scripted(AIMessage("하나"), AIMessage("둘"), AIMessage("셋"))
    agent = m.create_agent(model, [], checkpointer=m.InMemorySaver())

    agent.invoke({"messages": [HumanMessage("첫째")]}, thread("a"))
    agent.invoke({"messages": [HumanMessage("둘째")]}, thread("a"))
    agent.invoke({"messages": [HumanMessage("새 대화")]}, thread("b"))

    assert [len(messages) for messages in model.seen] == [1, 3, 1]


def test_stream_reports_each_step(use, scripted, calls):
    m = use("agent", "create_agent")
    model = scripted(calls(("ping", {})), AIMessage("끝"))
    agent = m.create_agent(model, [ping])

    steps = list(agent.stream({"messages": [HumanMessage("핑")]}, stream_mode="updates"))

    assert [name for step in steps for name in step] == ["model", "tools", "model"]
    assert steps[1]["tools"]["messages"][0].content == "pong"
