"""같은 테스트를 내 구현(mini)과 라이브러리(real)에 똑같이 돌린다. 아직 안 만든 mini는 건너뛴다."""

import importlib
from types import SimpleNamespace

import pytest
from langchain.messages import AIMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatResult

REAL = {
    "agent": {
        "create_agent": "langchain.agents",
        "tool": "langchain.tools",
        "ToolRuntime": "langchain.tools",
        "InMemorySaver": "langgraph.checkpoint.memory",
        "wrap_tool_call": "langchain.agents.middleware",
        "before_model": "langchain.agents.middleware",
    },
    "graph": {
        "StateGraph": "langgraph.graph",
        "START": "langgraph.graph",
        "END": "langgraph.graph",
        "InvalidUpdateError": "langgraph.errors",
        "GraphRecursionError": "langgraph.errors",
        "SqliteSaver": "langgraph.checkpoint.sqlite",
        "interrupt": "langgraph.types",
        "Command": "langgraph.types",
    },
}


def load(source, area, names):
    found = {}
    for name in names:
        path = f"mini.{area}" if source == "mini" else REAL[area][name]
        try:
            found[name] = getattr(importlib.import_module(path), name)
        except ModuleNotFoundError as error:
            if source == "mini" and (error.name or "").split(".")[0] == "mini":
                pytest.skip(f"{path}를 아직 만들지 않음")
            raise
        except AttributeError:
            pytest.skip(f"{path}.{name}을 아직 만들지 않음")
    return SimpleNamespace(**found)


@pytest.fixture(params=["mini", "real"])
def use(request):
    return lambda area, *names: load(request.param, area, names)


class ScriptedModel(BaseChatModel):
    """정해진 답을 순서대로 돌려주는 가짜 모델. API 키가 필요 없다."""

    script: list
    seen: list = []

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        reply = self.script[len(self.seen) - 1]
        return ChatResult(generations=[ChatGeneration(message=reply)])


@pytest.fixture
def scripted():
    return lambda *replies: ScriptedModel(script=list(replies), seen=[])


@pytest.fixture
def calls():
    """calls(("도구", {인자}), ...) → 그 도구들을 부르는 AIMessage. id는 t0, t1, ..."""

    def make(*requests):
        return AIMessage(
            "",
            tool_calls=[
                {"name": name, "args": args, "id": f"t{i}"}
                for i, (name, args) in enumerate(requests)
            ],
        )

    return make
