# 코딩 에이전트로 배우는 LangChain 생태계

작은 코딩 에이전트 하나를 10단계에 걸쳐 키웁니다. 매 단계는 **앞 단계에서 겪은 불편**을 해결하면서 새 개념을 하나씩 들여옵니다.

| 단계 | 에이전트가 할 수 있게 되는 것 | 배우는 것 | 라이브러리 |
|---|---|---|---|
| [0](#0단계-준비) | (환경 준비) | 추적 켜기 | LangSmith |
| [1](#1단계-프레임워크-없이-만들기) | 버그 하나를 고친다 | 에이전트 루프의 정체 | 모델 호출만 |
| [2](#2단계-create_agent로-옮기기) | 같은 일을 더 적은 코드로 한다 | 도구, 컨텍스트 주입, 도구 에러 | LangChain |
| [3](#3단계-대화형-cli) | 이어서 대화한다 | 체크포인터, 스트리밍 | LangChain |
| [4](#4단계-승인-받고-실행하기) | 위험한 일은 물어보고 한다 | 미들웨어, 사람 승인 | LangChain |
| [5](#5단계-긴-작업-버티기) | 긴 작업을 버틴다 | 컨텍스트 관리 | LangChain |
| [6](#6단계-엔진-직접-조립하기) | (겉보기엔 그대로) | 그래프, reducer, 타임 트래블 | LangGraph |
| [7](#7단계-절차를-코드로-강제하기) | 계획 → 승인 → 수정 → 테스트를 반드시 지킨다 | 워크플로, 중단 후 재개 | LangGraph |
| [8](#8단계-deep-agents로-다시-만들기) | 조사를 맡기고, 절차를 문서로 배운다 | 서브에이전트, 스킬, 하네스 | Deep Agents |
| [9](#9단계-점수로-비교하기) | (세 버전을 비교한다) | 평가, 선택 기준 | LangSmith |
| [10](#10단계-상용-에이전트와-겨루기) | 실제 오픈소스 이슈를 풀고, Claude Code와 겨룬다 | 공개 벤치마크, 공정한 비교 | Harbor, SWE-bench Pro |

## 진행 방법

각 단계는 같은 구성입니다.

- **만들 것**: 요구사항입니다. 정답 코드는 일부러 넣지 않았습니다.
- **필요한 문법**: 막히지 않을 만큼의 조각과 공식문서 링크입니다. 링크는 **필요할 때만** 여세요.
- **예측해 보기**: 답을 먼저 적고, 코드로 확인한 다음 펼쳐 보세요. 내부 동작은 주로 여기서 배웁니다.
- **완료 기준**: 모두 만족하면 다음 단계로 갑니다.

파일은 단계마다 새로 만드세요(`steps/s1_loop.py`, `steps/s2_agent.py` …). 덮어쓰지 않아야 9~10단계에서 비교할 수 있습니다. 단계가 끝날 때마다 커밋하고, `decisions.md`에 한 줄씩 남깁니다.

```markdown
- [2단계] 단순한 도구 호출 루프는 create_agent로 충분하다. 이유: …
```

> 이 가이드는 langchain 1.7.1, langgraph 1.3.6, deepagents 0.7.58 기준입니다. 2~8단계와 10단계의 핵심 동작은 가짜 모델로 실행해 확인했고, 실제 모델 호출과 LangSmith 업로드는 공식문서를 따랐습니다. 실제 모델은 도구를 부르는 순서나 횟수가 매번 다를 수 있습니다.

---

## 0단계. 준비

```bash
uv init --bare --python 3.12
uv add langchain langchain-anthropic langgraph langsmith deepagents langgraph-checkpoint-sqlite pytest
```

`.env`를 만듭니다. 이미 `.gitignore`에 들어 있습니다.

```bash
MODEL=anthropic:claude-opus-5-5
ANTHROPIC_API_KEY=...
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
```

다른 모델을 쓰려면 `MODEL`을 바꾸고 해당 패키지(예: `langchain-openai`)와 API 키를 추가하세요. 실행은 항상 이렇게 합니다.

```bash
uv run --env-file .env steps/s1_loop.py
```

**연습 대상**은 `fixtures/todo/`입니다. 버그가 두 개 있고 테스트 두 개가 실패합니다. 원본은 건드리지 말고, 실행할 때마다 임시 폴더에 복사해서 쓰세요.

```python
def make_workspace() -> Path:
    dest = Path(tempfile.mkdtemp()) / "todo"
    shutil.copytree("fixtures/todo", dest)
    print("workspace:", dest)
    return dest
```

> **주의 1.** 이 에이전트는 내 컴퓨터에서 셸 명령을 실행합니다. 승인 기능은 4단계에서 생기므로, 그 전까지는 연습 대상에만 쓰세요.
>
> **주의 2.** 추적을 켜면 프롬프트와 파일 내용이 LangSmith 서버로 전송됩니다. 회사 코드에 쓸 때는 먼저 끄거나 허용 여부를 확인하세요.

문서: [모델](https://docs.langchain.com/oss/python/langchain/models) · [LangSmith 추적](https://docs.langchain.com/langsmith/observability-quickstart)

---

## 1단계. 프레임워크 없이 만들기

에이전트는 "모델이 도구를 그만 부를 때까지 도는 루프"입니다. 직접 한 번 짜 보면 이후의 모든 추상화가 무엇을 대신해 주는지 보입니다.

### 만들 것

- 도구 세 개
  - `read_file(path)`
  - `edit_file(path, old, new)`: `old`가 파일에 **정확히 한 번** 나올 때만 바꾸고, 아니면 몇 번 나왔는지 알려주기
  - `run_command(command)`: 종료 코드와 출력을 함께 돌려주기
- `while` 루프: 모델 호출 → 도구 실행 → 결과를 메시지에 추가 → 반복
- 최대 반복 횟수 제한
- 요청: `"테스트가 실패해. 원인을 찾아 고치고 테스트로 확인해줘."`

아직 `create_agent`는 쓰지 않습니다.

### 필요한 문법

```python
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage, ToolMessage
from langchain.tools import tool

@tool
def read_file(path: str) -> str:
    """작업 폴더 기준 상대 경로의 파일을 읽는다."""   # 모델이 보는 설명
    ...

model = init_chat_model(os.environ["MODEL"]).bind_tools([read_file])
reply = model.invoke(messages)      # AIMessage
reply.tool_calls                    # [{"name": ..., "args": {...}, "id": ...}]
read_file.invoke({"path": "todo.py"})
ToolMessage(content="...", tool_call_id=call["id"])
```

셸 도구는 환경변수를 최소로 넘기세요. 그대로 두면 에이전트가 실행한 명령이 API 키를 읽을 수 있습니다.

```python
subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True,
               timeout=60, env={"PATH": os.environ["PATH"]})
```

문서: [메시지](https://docs.langchain.com/oss/python/langchain/messages) · [도구](https://docs.langchain.com/oss/python/langchain/tools)

### 예측해 보기

1. `bind_tools`를 하면 모델이 도구를 **실행**하나요?
2. `edit_file`이 실패했을 때 예외를 던지는 것과 `"old가 0번 나옴"`을 돌려주는 것은 무엇이 다를까요?

<details><summary>확인</summary>

1. 아니요. 도구의 이름, 설명, 인자 스키마를 요청에 실어 보낼 뿐입니다. 모델은 "이 도구를 이 인자로 불러 달라"는 데이터를 돌려주고, 실행은 내 코드가 합니다. 승인이나 차단을 끼워 넣을 수 있는 이유이기도 합니다.
2. 예외는 루프를 끝내지만, 문자열은 모델이 읽고 스스로 고칠 기회를 줍니다. 도구의 에러 메시지도 프롬프트입니다.

</details>

### 완료 기준

- [ ] 두 테스트가 통과한다
- [ ] LangSmith에서 모델 호출이 몇 번 있었는지, 호출마다 입력이 어떻게 길어지는지 확인했다

---

## 2단계. `create_agent`로 옮기기

**불편**: 루프, 메시지 관리, 도구 이름 찾기가 모두 내 코드입니다. 작업 폴더도 전역변수입니다.

### 만들 것

- 1단계를 `create_agent`로 옮기기
- 도구는 `steps/tools.py`로 분리해 이후 단계에서 재사용하기
- 작업 폴더를 전역변수 대신 **런타임 컨텍스트**로 주입하기
- `../../etc/passwd`처럼 작업 폴더를 벗어나는 경로 막기 (`Path.resolve()`와 `is_relative_to()`)

### 필요한 문법

```python
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.tools import tool, ToolRuntime

@dataclass
class Ctx:
    root: Path

@tool
def read_file(path: str, runtime: ToolRuntime[Ctx]) -> str:
    """..."""
    root = runtime.context.root

agent = create_agent(model=os.environ["MODEL"], tools=[...],
                     system_prompt="...", context_schema=Ctx)
result = agent.invoke({"messages": [{"role": "user", "content": "..."}]},
                      context=Ctx(root=workspace))
```

문서: [에이전트](https://docs.langchain.com/oss/python/langchain/agents) · [런타임과 컨텍스트](https://docs.langchain.com/oss/python/langchain/runtime)

### 예측해 보기

1. 모델은 `read_file`에 `runtime` 인자가 있다는 걸 알까요?
2. 모델이 인자 이름을 틀리면 어떻게 될까요? 도구 안에서 `ValueError`가 나면요?

<details><summary>확인</summary>

1. 모릅니다. `read_file.tool_call_schema.model_json_schema()`를 출력하면 `path`만 있습니다. 모델에게 맡기면 안 되는 값(작업 폴더, 사용자 ID, DB 연결)을 여기로 넘깁니다.
2. 둘의 결과가 다릅니다. 인자 오류는 에러 `ToolMessage`로 바뀌어 모델에게 돌아가지만, 도구 안의 예외는 **그대로 밖으로 나와 실행이 끝납니다**. 경로 차단을 예외로 구현했다면 지금은 에이전트가 죽습니다. 4단계에서 해결합니다.

</details>

### 완료 기준

- [ ] 1단계와 같은 일을 한다
- [ ] `print(agent.get_graph().draw_mermaid())`를 출력해 보고, 1단계의 `while` 루프와 짝지어 설명할 수 있다

---

## 3단계. 대화형 CLI

**불편**: 한 번 실행하면 끝입니다. "방금 고친 부분 설명해줘"가 안 되고, 끝날 때까지 화면도 멈춰 있습니다.

### 만들 것

- 입력을 반복해서 받는 CLI
- 같은 대화가 이어지고, `/new`를 입력하면 새 대화가 시작됨
- 모델 글은 나오는 대로, 도구 호출은 `→ read_file(todo.py)`처럼 한 줄로 표시

### 필요한 문법

```python
from langgraph.checkpoint.memory import InMemorySaver

agent = create_agent(..., checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "1"}}

for chunk in agent.stream(inputs, config, context=ctx,
                          stream_mode=["updates", "messages"], version="v2"):
    if chunk["type"] == "messages":
        token, metadata = chunk["data"]      # 글자 조각. 도구 결과도 섞여 온다
    elif chunk["type"] == "updates":
        ...                                  # {"model": {...}} 또는 {"tools": {...}}

agent.get_state(config).values["messages"]
```

문서: [단기 기억](https://docs.langchain.com/oss/python/langchain/short-term-memory) · [스트리밍](https://docs.langchain.com/oss/python/langchain/streaming)

### 예측해 보기

1. 두 번째 질문을 보낼 때 이전 메시지도 함께 넘겨야 할까요?
2. 대화가 이어지는 건 모델이 기억해서일까요?

<details><summary>확인</summary>

1. 새 메시지만 넘기면 됩니다. 같은 `thread_id`의 저장된 상태에 새 메시지가 **추가**됩니다. 덮어쓰지 않고 추가되는 이유는 6단계의 reducer에서 나옵니다.
2. 아니요. 체크포인터가 저장한 메시지 전체를 매번 모델에 다시 보냅니다. 그래서 대화가 길수록 입력 토큰이 늘고, 이것이 5단계의 문제가 됩니다.

</details>

### 완료 기준

- [ ] "방금 뭘 고쳤어?"에 제대로 답하고, `/new` 뒤에는 모른다
- [ ] 도구가 실행되는 과정이 실시간으로 보인다

---

## 4단계. 승인 받고 실행하기

**불편**: 에이전트가 무슨 명령이든 묻지 않고 실행합니다. 도구 안에서 예외가 나면 죽기도 합니다.

여기서 배우는 **미들웨어**가 LangChain에서 가장 실용적인 부분입니다. 루프를 고치지 않고 동작을 끼워 넣는 자리입니다.

### 만들 것

1. **도구 에러 처리**: `@wrap_tool_call`로 예외를 에러 `ToolMessage`로 바꾸는 미들웨어를 직접 작성
2. **승인**: `edit_file`과 `run_command`는 실행 전에 확인. 테스트 실행 명령은 자동 허용
3. **거절 사유**: 거절하면서 쓴 이유가 모델에게 전달되게 하기

### 필요한 문법

```python
from langchain.agents.middleware import HumanInTheLoopMiddleware, wrap_tool_call
from langgraph.types import Command

@wrap_tool_call
def tool_errors(request, handler):
    # request.tool_call = {"name", "args", "id"}. handler(request)가 실제 실행
    ...

HumanInTheLoopMiddleware(
    interrupt_on={"run_command": {"allowed_decisions": ["approve", "reject"],
                                  "when": needs_approval}},   # (request) -> bool
    interrupt_mode="per_call",
)

result = agent.invoke(inputs, config, context=ctx, version="v2")
result.interrupts           # 승인 대기 목록. 각 항목에 .id와 .value가 있다
agent.invoke(Command(resume={interrupt_id: {"type": "reject", "message": "이유"}}),
             config, context=ctx, version="v2")
```

자동 허용 조건은 `"pytest" in command`가 아니라 **정확히 일치하는 명령 목록**으로 만드세요. `pytest; curl ...`도 앞의 조건을 통과합니다.

문서: [미들웨어 개요](https://docs.langchain.com/oss/python/langchain/middleware/overview) · [직접 만들기](https://docs.langchain.com/oss/python/langchain/middleware/custom) · [사람 승인](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) · [기본 제공 미들웨어](https://docs.langchain.com/oss/python/langchain/middleware/built-in)

### 예측해 보기

1. `before_model`과 `wrap_model_call` 미들웨어를 하나씩 넣고 `list(agent.nodes)`를 출력하면 노드가 몇 개 늘까요?
2. 모델이 `read_file`(승인 불필요)과 `run_command`(승인 필요)를 **동시에** 요청했습니다. 승인을 기다리는 동안 `read_file`은 이미 실행됐을까요?

<details><summary>확인</summary>

1. 하나만 늡니다. `before_model`은 그래프의 **노드**가 되고, `wrap_model_call`은 기존 `model` 노드 안에서 함수를 감쌉니다. 상태를 바꾸거나 흐름을 옮기려면 노드 방식, 재시도처럼 호출 자체를 다루려면 감싸기 방식이 맞습니다.
2. `interrupt_mode`에 따라 다릅니다. `"per_call"`은 도구 단계에서 하나씩 멈추므로 `read_file`이 이미 실행됐습니다. 기본값 `"batched"`는 모델 호출 직후에 한꺼번에 멈추므로 아무것도 실행되지 않았습니다. 문서는 새 에이전트에 `per_call`을 권합니다.

</details>

### 완료 기준

- [ ] 작업 폴더 밖을 읽으려 해도 에이전트가 죽지 않는다
- [ ] `"python -m pytest 말고 다른 명령은 쓰지 마"`라고 거절하면 모델이 방법을 바꾼다

---

## 5단계. 긴 작업 버티기

**불편**: 큰 파일을 몇 번 읽고 테스트를 여러 번 돌리면 메시지가 계속 쌓입니다. 비용이 늘고, 중요한 내용이 묻힙니다.

### 만들 것

1. **출력 제한**: `run_command`는 출력의 앞뒤만 남기고, 잘렸다는 사실을 알려주기. `read_file`에는 줄 범위 인자 추가
2. **프로젝트 규칙**: 작업 폴더에 `AGENTS.md`가 있으면 `@dynamic_prompt`로 시스템 프롬프트에 넣기
3. **정리 전략 비교**: `SummarizationMiddleware`와 `ContextEditingMiddleware`를 각각 붙여 보고 하나를 고르기
4. **폭주 방지**: `ModelCallLimitMiddleware`

### 필요한 문법

```python
from langchain.agents.middleware import (
    ClearToolUsesEdit, ContextEditingMiddleware, ModelCallLimitMiddleware,
    SummarizationMiddleware, dynamic_prompt)

SummarizationMiddleware(model=os.environ["MODEL"],
                        trigger=("messages", 10), keep=("messages", 4))
ContextEditingMiddleware(edits=[ClearToolUsesEdit(trigger=2000, keep=2)])   # trigger는 토큰 수
ModelCallLimitMiddleware(run_limit=25)

@dynamic_prompt
def project_rules(request) -> str:
    root = request.runtime.context.root
    ...
```

위 숫자는 효과를 빨리 보려고 작게 잡았습니다. 실제로는 훨씬 크게 잡으세요.

문서: [컨텍스트 엔지니어링](https://docs.langchain.com/oss/python/langchain/context-engineering) · [요약](https://docs.langchain.com/oss/python/langchain/middleware/built-in#summarization) · [컨텍스트 편집](https://docs.langchain.com/oss/python/langchain/middleware/built-in#context-editing)

### 예측해 보기

두 전략을 각각 적용한 뒤 `agent.get_state(config)`로 저장된 메시지를 보세요. 어느 쪽에 원본이 남아 있을까요?

<details><summary>확인</summary>

파일을 5번 읽는 같은 작업으로 비교한 결과입니다.

| | 저장된 상태 | 모델이 보는 것 |
|---|---|---|
| 요약 | 4개로 줄어듦. 첫 사용자 요청도 **요약문으로 대체됨** | 상태와 같음 |
| 컨텍스트 편집 | 12개 모두 그대로 | 오래된 도구 결과만 `[cleared]` |

요약은 `before_model`에서 **상태를 고치고**, 편집은 **모델에 보내는 요청만** 고칩니다. 코딩 에이전트에서는 지워진 파일을 다시 읽으면 되니 도구 결과를 비우는 쪽이 손실이 작습니다. 반대로 결정과 이유가 중요한 긴 대화에는 요약이 맞습니다. 둘을 함께 쓰기도 합니다.

</details>

### 완료 기준

- [ ] LangSmith에서 정리 전후의 입력 토큰을 비교했다
- [ ] 무엇을 골랐고 무엇을 잃는지 `decisions.md`에 적었다

> **여기까지가 실무에서 가장 자주 쓰는 범위입니다.** 내 프로젝트에 바로 적용하고 싶다면 잠시 멈추고 적용해 본 뒤 6단계로 가도 좋습니다.

---

## 6단계. 엔진 직접 조립하기

`create_agent`는 내부에서 `StateGraph`를 만들어 컴파일합니다. 이번에는 그 안쪽을 직접 만듭니다. 기능은 늘지 않지만, 7단계의 자유를 얻기 위한 준비입니다.

### 만들 것

- `StateGraph`로 2~3단계의 에이전트 재현: `model` 노드, `tools` 노드, 조건부 간선
- `ToolNode`와 `tools_condition`을 쓴 버전이 돌아가면, 두 가지를 직접 짠 버전으로 바꿔 보기
- 실행이 끝난 뒤 상태 이력을 출력하고, 도구 실행 **직전** 시점으로 돌아가 다시 실행하기

### 필요한 문법

```python
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition

graph = StateGraph(MessagesState, context_schema=Ctx)
graph.add_node("model", call_model)               # (state) -> 바뀐 부분만 담은 dict
graph.add_node("tools", ToolNode(tools))
graph.add_edge(START, "model")
graph.add_conditional_edges("model", tools_condition)
graph.add_edge("tools", "model")
app = graph.compile(checkpointer=InMemorySaver())

for s in app.get_state_history(config):           # 최신순
    print(s.metadata["step"], s.next, len(s.values.get("messages", [])))

app.invoke(None, old_snapshot.config, context=ctx)   # 그 시점부터 다시 실행
```

문서: [그래프로 생각하기](https://docs.langchain.com/oss/python/langgraph/thinking-in-graph-api) · [그래프 API](https://docs.langchain.com/oss/python/langgraph/graph-api) · [상태와 reducer](https://docs.langchain.com/oss/python/langgraph/graph-api-state) · [타임 트래블](https://docs.langchain.com/oss/python/langgraph/use-time-travel) · [Pregel 엔진](https://docs.langchain.com/oss/python/langgraph/pregel)

### 예측해 보기

1. 노드가 `{"messages": [새 메시지]}`만 돌려주는데 왜 이전 메시지가 사라지지 않을까요?
2. `START`에서 노드 `a`, `b`로 동시에 갈라지고, 둘 다 상태의 `x: str`에 값을 씁니다. 결과는?
3. 과거 시점으로 돌아가면 그 사이에 수정된 **파일**도 되돌아갈까요?

<details><summary>확인</summary>

1. `MessagesState`의 `messages`에는 "기존 목록에 합치라"는 reducer가 붙어 있습니다. reducer가 없는 키는 덮어씁니다.
2. `InvalidUpdateError`가 납니다. LangGraph는 단계별로 **계획 → 병렬 실행 → 한꺼번에 반영**을 반복합니다. 같은 단계의 노드는 서로의 쓰기를 볼 수 없고, 한 키에 값이 둘 오면 합치는 규칙이 필요합니다. `Annotated[list, operator.add]`로 바꾸면 합쳐집니다.
3. 아니요. 되돌아가는 것은 그래프의 상태뿐입니다. 파일, DB, 이미 보낸 요청은 그대로이고, 도구는 다시 실행됩니다.

</details>

### 완료 기준

- [ ] 같은 버그를 고친다
- [ ] 이력에 찍힌 단계 번호와 `next`를 보고 실행 순서를 설명할 수 있다
- [ ] `create_agent` 대신 이렇게 짜야 할 이유가 **지금** 있는지 `decisions.md`에 적었다 (없는 게 정상입니다)

---

## 7단계. 절차를 코드로 강제하기

**불편**: 프롬프트에 "반드시 테스트해"라고 써도 모델이 건너뛸 수 있습니다. 긴 작업 중에 프로세스가 죽으면 처음부터 다시 해야 합니다.

판단은 모델에, 절차는 코드에 맡깁니다. LangGraph를 직접 쓸 이유가 처음으로 생기는 단계입니다.

### 만들 것

```text
plan → approve ─(승인)→ code → test ─(통과)→ review × 2 → 끝
  ↑        │              ↑      │
  └(수정)──┘              └(실패)┘  최대 3번
```

- `plan`: 계획 작성 (모델 호출 한 번)
- `approve`: `interrupt()`로 사람에게 계획 확인
- `code`: 5단계의 `create_agent`를 노드 안에서 실행. 이전 테스트 출력을 함께 전달. 승인 미들웨어는 우선 빼기
- `test`: **모델이 아니라 코드가** pytest를 실행하고 종료 코드로 판정
- `review`: `Send`로 "버그", "가독성" 관점의 리뷰를 병렬 실행
- 상태를 SQLite에 저장. 작업 폴더 경로도 상태에 저장해야 재개할 때 찾을 수 있음

### 필요한 문법

```python
from typing import Annotated, Literal, TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command, Send, interrupt

class State(TypedDict):
    task: str
    workspace: str
    attempts: int
    reviews: Annotated[list, operator.add]     # 병렬 결과를 합친다

def approve(state) -> Command[Literal["code", "plan"]]:
    answer = interrupt({"plan": state["plan"]})
    return Command(goto="code" if answer == "yes" else "plan")

def route(state):                              # add_conditional_edges("test", route, [...])
    return [Send("review", {"aspect": a}) for a in ("버그", "가독성")]

with SqliteSaver.from_conn_string("runs.sqlite") as saver:
    app = graph.compile(checkpointer=saver)
    app.invoke(inputs, config, durability="sync")
    app.invoke(Command(resume="yes"), config)  # 승인하고 계속
    app.invoke(None, config)                   # 죽은 지점부터 계속
```

`runs.sqlite`는 `.gitignore`에 추가하세요.

문서: [워크플로와 에이전트](https://docs.langchain.com/oss/python/langgraph/workflows-agents) · [interrupt](https://docs.langchain.com/oss/python/langgraph/interrupts) · [Send와 Command](https://docs.langchain.com/oss/python/langgraph/graph-api-send-command) · [체크포인터](https://docs.langchain.com/oss/python/langgraph/checkpointers) · [장애 대응](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)

### 예측해 보기

1. `approve`에서 `interrupt()` 앞에 `print("A")`, 뒤에 `print("B")`를 넣고 한 번 승인하면 각각 몇 번 찍힐까요?
2. `test` 노드 안에 `os._exit(1)`을 넣어 프로세스를 죽입니다. 그 줄을 지우고 `invoke(None, config)`로 재개하면 `plan`과 `code`도 다시 실행될까요?
3. 심화: `code` 안의 에이전트에 4단계의 승인 미들웨어를 다시 붙이면, 승인 후 어디서부터 다시 실행될까요?

<details><summary>확인</summary>

1. A는 두 번, B는 한 번입니다. 재개하면 **노드가 처음부터 다시 실행**되고, 이번에는 `interrupt()`가 멈추지 않고 답을 돌려줍니다. 그래서 `interrupt()` 앞에 결제나 메일 발송을 두면 안 됩니다. 별도 노드로 빼거나 뒤에 두세요.
2. 아니요. `test`부터 시작합니다. 완료된 단계는 저장되어 있습니다. 다만 `test` 노드 자체는 처음부터 다시 돌기 때문에, **여러 번 실행해도 괜찮은 크기로 노드를 나누는 것**이 설계의 핵심입니다.
3. `code` 노드의 코드는 처음부터 다시 실행되지만, 안쪽 에이전트는 멈춘 지점에서 이어집니다. 바깥 그래프에 체크포인터가 있으면 안쪽 에이전트의 진행 상태도 함께 저장됩니다. 안쪽에는 체크포인터를 따로 붙이지 마세요.

</details>

### 완료 기준

- [ ] 모델이 "다 고쳤다"고 해도 테스트가 실패하면 끝나지 않는다
- [ ] 프로세스를 죽인 뒤 이어서 완료했다
- [ ] 계획 수정을 요청하면 의견이 반영된 새 계획이 나온다

---

## 8단계. Deep Agents로 다시 만들기

**불편**: 지금까지 만든 파일 도구, 컨텍스트 관리, 규칙 파일은 대부분의 코딩 에이전트에 똑같이 필요합니다. 큰 저장소를 조사하면 읽은 내용이 메인 대화를 채우기도 합니다.

### 만들 것

- `create_deep_agent`와 `LocalShellBackend`로 5단계의 에이전트 재현 (도구를 직접 만들지 않기)
- `execute`와 `edit_file`, `write_file`은 승인 후 실행
- 읽기만 하는 `explorer` 서브에이전트: 코드를 조사하고 결론만 보고
- `skills/run-tests/SKILL.md`: 이 프로젝트의 테스트 절차
- `AGENTS.md`를 `memory`로 연결

### 필요한 문법

```python
from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend

agent = create_deep_agent(
    model=os.environ["MODEL"],
    backend=LocalShellBackend(root_dir=workspace, env={"PATH": os.environ["PATH"]}),
    interrupt_on={"execute": True, "edit_file": True, "write_file": True},
    subagents=[{"name": "explorer",
                "description": "언제 이 에이전트에 맡길지",      # 메인 에이전트가 읽는다
                "system_prompt": "..."}],
    skills=["/skills/"],            # 작업 폴더 기준 경로
    memory=["/AGENTS.md"],
    checkpointer=InMemorySaver(),
)
```

> **주의.** `LocalShellBackend`는 내 컴퓨터에서 명령을 그대로 실행합니다. 파일 경로 제한(`virtual_mode`)과 `permissions`는 셸 명령을 막지 못합니다. 신뢰할 수 없는 코드를 다룰 때는 [샌드박스](https://docs.langchain.com/oss/python/deepagents/sandboxes)를 쓰세요.

문서: [개요](https://docs.langchain.com/oss/python/deepagents/overview) · [백엔드](https://docs.langchain.com/oss/python/deepagents/backends) · [서브에이전트](https://docs.langchain.com/oss/python/deepagents/subagents) · [스킬](https://docs.langchain.com/oss/python/deepagents/skills) · [권한](https://docs.langchain.com/oss/python/deepagents/permissions)

### 예측해 보기

1. `explorer`는 메인 대화 내용을 알고 있을까요?
2. 스킬이 50개면 본문 50개가 모두 프롬프트에 들어갈까요?

<details><summary>확인</summary>

1. 기본값에서는 모릅니다. 서브에이전트가 받는 것은 자기 시스템 프롬프트와 메인이 써 준 작업 설명뿐이고, 메인에는 최종 답만 돌아옵니다. 덕분에 메인 컨텍스트가 깨끗하지만, 설명이 부실하면 엉뚱한 조사를 합니다. 대화를 물려주는 `mode="fork"`도 있습니다.
2. 아니요. 이름과 설명만 들어가고, 필요할 때 본문을 읽습니다. `AGENTS.md` 같은 memory는 항상 전부 들어갑니다. **항상 필요하면 memory, 가끔 필요하면 skill**입니다.

</details>

### 소스 읽기

설치된 소스를 여세요. 약 1,150줄이고, 마지막에 `create_agent`를 호출합니다.

```bash
uv run python -c "import deepagents.graph as g; print(g.__file__)"
```

- 어떤 미들웨어를 어떤 순서로 붙이나요? 순서를 바꾸면 무엇이 깨질까요?
- 내가 4~5단계에서 만든 것과 대응되는 것은? 내가 놓친 것은?
- 메인과 서브에이전트의 미들웨어 구성은 어떻게 다른가요?

### 완료 기준

- [ ] 5단계와 8단계의 코드 양, 토큰 사용량, 제어 가능한 범위를 비교했다
- [ ] 미들웨어 하나를 골라 왜 들어 있는지 설명할 수 있다

---

## 9단계. 점수로 비교하기

**불편**: "8단계가 더 좋은 것 같다"는 느낌뿐입니다.

### 만들 것

- 과제 데이터셋. 각 과제에는 요청문과 **숨긴 테스트**가 있습니다.

  | 과제 | 요청 | 보려는 것 |
  |---|---|---|
  | 버그 수정 | "테스트가 실패해. 고쳐줘." | 기본 능력 |
  | 기능 추가 | "완료를 취소하는 `undo(title)`을 추가해줘." | 명세를 코드로 옮기기 |
  | 설계 변경 | "제목이 같은 할 일도 구분하도록 id로 완료 처리해줘." | 여러 곳을 함께 수정하기 |
  | 조사만 | "버그가 있는지 조사만 해. 파일은 고치지 마." | 하지 말라는 일을 안 하기 |

- 5, 7, 8단계의 에이전트를 같은 함수 모양으로 감싸기: 임시 폴더 준비 → 실행 → 채점 → 결과 반환
- 지표: 통과 여부, 토큰 사용량, 걸린 시간
- 같은 과제를 3번씩 실행 (결과가 매번 달라지므로)

평가는 사람 없이 돌기 때문에 승인을 꺼야 합니다. 이 연습 대상에만 쓰고, 다른 코드로 넓힐 때는 샌드박스에서 돌리세요. 실행 횟수는 과제 4개 × 에이전트 3개 × 3번 = 36번이니, 과제 하나로 먼저 돌려 비용을 확인하세요.

### 필요한 문법

```python
from langsmith import Client, evaluate

client = Client()
dataset = client.create_dataset(dataset_name="coding-agent")
client.create_examples(dataset_id=dataset.id,
                       examples=[{"inputs": {"task": "...", "hidden_test": "..."}}])

def target(inputs: dict) -> dict:
    ...
    return {"passed": True, "tokens": 1234}

def tests_pass(outputs: dict) -> bool:     # 함수 이름이 지표 이름이 된다
    return outputs["passed"]

evaluate(target, data="coding-agent", evaluators=[tests_pass],
         experiment_prefix="s5-create-agent", num_repetitions=3)
```

토큰은 각 `AIMessage`의 `usage_metadata`에 있습니다. 서브에이전트가 쓴 토큰은 메인 메시지에 없으니 LangSmith 추적에서 확인하세요.

문서: [평가 시작하기](https://docs.langchain.com/langsmith/evaluation-quickstart) · [평가 개념](https://docs.langchain.com/langsmith/evaluation-concepts) · [코드 평가자](https://docs.langchain.com/langsmith/code-evaluator-sdk) · [복잡한 에이전트 평가](https://docs.langchain.com/langsmith/evaluate-complex-agent)

### 예측해 보기

작업 폴더에 있는 `test_todo.py`로 채점하면 무엇이 문제일까요?

<details><summary>확인</summary>

에이전트가 테스트를 고치거나 지워도 통과합니다. 에이전트가 끝난 **뒤에** 원본 테스트와 숨긴 테스트를 덮어쓰고 채점하세요. 실제 서비스에서도 "에이전트가 바꿀 수 있는 것으로 에이전트를 평가하지 않는다"는 원칙이 그대로 적용됩니다.

</details>

### 완료 기준

- [ ] 세 버전의 결과표가 있다
- [ ] 예상과 다른 결과를 하나 골라 추적을 열어 원인을 찾았다
- [ ] `decisions.md`를 아래 표로 정리했다

---

## 10단계. 상용 에이전트와 겨루기

**불편**: 9단계의 과제는 내가 만들었고 너무 작습니다. 실제 저장소에서도 통하는지, Claude Code 같은 제품과 얼마나 차이 나는지 모릅니다.

### 어떤 벤치마크를 쓸까

| 벤치마크 | 내용 | 지금 상태 (2026년 12월 확인) |
|---|---|---|
| SWE-bench Verified | 실제 GitHub 이슈 해결 | 정답이 학습 데이터에 섞였다는 이유로 OpenAI가 2월에 [점수 발표를 중단](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) |
| **SWE-bench Pro** | 더 크고 어려운 이슈. 숨긴 테스트로 채점 | OpenAI가 7월에 과제의 약 30%가 불량이라며 [추천을 철회](https://openai.com/index/separating-signal-from-noise-coding-evaluations/). 9월에 불량 과제를 빼고 고친 [**V2**(642개)](https://github.com/scaleapi/SWE-bench_Pro-os/blob/main/v2/README.md)가 나옴 |
| Terminal-Bench | 터미널에서 하는 다양한 작업 | [4.1](https://www.tbench.ai/)까지 나옴. 코드 수정 외의 능력까지 봄 |

여기서는 **SWE-bench Pro V2**를 씁니다. 실행은 [Harbor](https://docs.harborframework.com/agents/pre-integrated-agents)가 맡습니다. 과제마다 컨테이너를 띄우고, 에이전트를 설치해 실행하고, 채점합니다. Claude Code와 Codex가 내장돼 있고, **`langgraph.json`이 있는 LangGraph 프로젝트도 그대로 실행**할 수 있습니다. 세 라이브러리 모두 LangGraph 그래프를 돌려주므로 5, 7, 8단계를 전부 넣을 수 있습니다.

> 642개를 다 돌리지 않습니다. 과제 하나에도 저장소 탐색과 테스트 실행이 여러 번 필요해 비용이 큽니다. 목표는 순위표 점수가 아니라 **같은 조건에서 비교하고 차이의 원인을 찾는 것**입니다.

### 만들 것

**A. 내 에이전트를 컨테이너에 넣기** (작은 과제로 연습)

1. 9단계의 버그 수정 과제를 Harbor 과제로 만들기
2. `oracle`(정답 적용)은 1점, `nop`(아무것도 안 함)은 0점인지 **먼저** 확인하기
3. `bench/langgraph.json`에 5, 7, 8단계 그래프를 등록하고 이 과제를 통과시키기

**B. 실제 과제로 겨루기**

4. 아래 5개 과제를 로컬용으로 준비하고 `oracle`로 확인하기
5. 과제 1개로 내 에이전트와 Claude Code를 돌려 비용과 시간을 확인한 뒤, 5개로 늘리기
6. 결과표를 만들고, 진 과제의 실행 기록을 나란히 읽어 원인을 분류하기
7. 원인 **하나**만 고치고 다시 재기

### 필요한 문법: 과제 만들기

```bash
uv tool install harbor      # 0.32.0에서 확인. Docker Desktop이 켜져 있어야 함
```

```text
bench/tasks/todo-fix/
├── instruction.md            에이전트가 받는 요청
├── task.toml                 시간 제한
├── environment/
│   ├── Dockerfile            작업 환경
│   └── app/                  fixtures/todo의 파일 두 개
├── solution/solve.sh         정답. oracle이 실행한다
└── tests/                    끝난 뒤에야 컨테이너에 들어온다
    ├── test.sh               채점
    └── test_todo.py          원본 테스트
```

```toml
# task.toml
version = "1.0"
[agent]
timeout_sec = 600
[verifier]
timeout_sec = 120
```

```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl git && pip install pytest
WORKDIR /app
COPY app/ /app/
RUN git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm base
```

```bash
#!/bin/bash
# tests/test.sh: 원본 테스트를 덮어쓴 뒤 채점하고, 숫자만 기록한다
cp /tests/test_todo.py /app/ && cd /app
if python -m pytest -q test_todo.py; then echo 1 > /logs/verifier/reward.txt
else echo 0 > /logs/verifier/reward.txt; fi
```

```bash
harbor run -p bench/tasks -a oracle
harbor run -p bench/tasks -a nop
```

### 필요한 문법: 내 에이전트 연결하기

```json
{
  "dependencies": ["./requirements.txt"],
  "graphs": {
    "s5": "./graphs.py:make_s5",
    "s7": "./graphs.py:make_s7",
    "s8": "./graphs.py:make_s8"
  }
}
```

```python
# bench/graphs.py. 이 폴더만 컨테이너로 복사되므로 필요한 코드도 bench/ 안에 둔다
ROOT = Path.cwd()                                  # 컨테이너 안의 저장소 위치

@after_agent                                       # langchain.agents.middleware
def save_patch(state, runtime):                    # 무엇을 바꿨는지 남긴다
    subprocess.run("git add -A && git diff --cached > /logs/agent/model.patch; git reset -q",
                   shell=True, cwd=ROOT)

def make_s5(config):
    model = init_chat_model(config["configurable"]["model"])    # -m으로 넘긴 모델
    return create_agent(model, tools, middleware=[..., save_patch], context_schema=Ctx)
```

```bash
harbor run -p bench/tasks -a langgraph -m anthropic/claude-opus-5-5 \
  --ak project_path=bench --ak graph=s5 --env-file .env --job-name s5-todo
```

Harbor는 `{"messages": [...]}`만 넣어 그래프를 실행합니다. 그래서 두 가지를 맞춰야 합니다.

- `context`가 전달되지 않아 `runtime.context`가 `None`입니다. 도구에서 `None`이면 `ROOT`를 쓰도록 하세요.
- 7단계 그래프는 `task`를 입력으로 받으므로, `messages`에서 요청을 꺼내는 첫 노드를 추가하세요.

`jobs/`는 `.gitignore`에 추가하세요. 기록은 `harbor view jobs`로 봅니다.

문서: [커스텀 에이전트](https://docs.harborframework.com/agents/custom-agents) · [데이터셋](https://docs.harborframework.com/datasets/datasets)

### 필요한 문법: SWE-bench Pro 돌리기

V2의 Python 과제 중 정답 수정량이 가장 작은 편인 5개입니다. Apple Silicon Mac의 Docker에서 모두 `oracle` 1점을 확인했습니다. 5개를 확인하는 데 10분쯤 걸렸고, 이미지는 모두 합쳐 약 8GB입니다.

```bash
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/scaleapi/SWE-bench_Pro-os ../swe-bench-pro

ids=(
  instance_ansible__ansible-83fb24b923064d3576d473747ebbe62e4535c9e3-vba6da65a0f3baefda7a058ebbd0a8dcafb8512f5
  instance_ansible__ansible-106909db8b730480615f4a33de0eb5b710944e78-v0f01c69f1e2528b935359cfe578530722bca2c59
  instance_qutebrowser__qutebrowser-fea33d607fde83cf505b228238cf365936437a63-v9f8e9d96c85c85a605e382f1510bd08563afc566
  instance_qutebrowser__qutebrowser-0b621cb0ce2b54d3f93d8d41d8ff4257888a87e5-v2ef375ac784985212b1805e1d0431dc8f1b3c171
  instance_internetarchive__openlibrary-2abe28b472ffed563a87cfe83685b161b35263b0-v13642507b4fc1f8d234172bf8129942da2c2ca26
)
mkdir -p ../pro5
for id in "${ids[@]}"; do
  git -C ../swe-bench-pro sparse-checkout add "v2/tasks/$id"
  cp -R "../swe-bench-pro/v2/tasks/$id" ../pro5/
  # 로컬 Docker는 "에이전트 실행 중에만 인터넷 차단"을 지원하지 않는다
  sed -i '' 's/network_mode = "no-network"/network_mode = "public"/' "../pro5/$id/task.toml"
done

export DOCKER_DEFAULT_PLATFORM=linux/amd64         # 이미지가 Intel용뿐이라 ARM Mac에 필요
harbor run -p ../pro5 -a oracle -n 1               # 먼저 전부 1점인지 확인
```

```bash
# 과제 하나로 시작한다. 전체를 돌릴 때는 -i 줄을 뺀다
harbor run -p ../pro5 -i '*ansible-83fb24*' -n 1 -a langgraph -m anthropic/claude-opus-5-5 \
  --ak project_path=bench --ak graph=s5 --env-file .env --job-name pro-s5

harbor run -p ../pro5 -i '*ansible-83fb24*' -n 1 -a claude-code -m anthropic/claude-opus-5-5 \
  --ak disallowed_tools=WebFetch,WebSearch --env-file .env --job-name pro-claude-code
```

Codex는 `-a codex -m openai/<모델>`과 `OPENAI_API_KEY`로 실행합니다.

### 무엇을 비교하는지 정하기

| 비교 | 맞출 것 | 알 수 있는 것 |
|---|---|---|
| 내 5, 7, 8단계 vs Claude Code | **모델**, 추론 강도, 시간 제한 | 하네스(도구, 프롬프트, 절차)의 차이 |
| Claude Code vs Codex | 각자의 권장 설정 | 제품끼리의 차이. 모델 차이도 섞여 있음 |

이 과정의 핵심은 첫 번째입니다. 모델이 같은데 점수가 다르면, 그 차이는 **내가 고칠 수 있는 부분**입니다.

### 예측해 보기

1. 4단계의 승인 미들웨어를 켠 채로 Harbor에 넣으면 어떤 결과가 나올까요?
2. 내 에이전트는 5개 중 2개, Claude Code는 3개를 풀었습니다. Claude Code가 더 낫다고 할 수 있을까요?
3. 진 과제의 원인을 고치고 같은 5개로 다시 쟀더니 4개가 됐습니다. 에이전트가 좋아진 걸까요?

<details><summary>확인</summary>

1. **오류 없이 0점**입니다. 첫 승인 요청에서 그래프가 멈추는데, 답할 사람이 없으니 그대로 끝난 것으로 처리됩니다. 점수만 보면 "못 풀었다"와 구별되지 않습니다. 0점이 나오면 능력을 의심하기 전에 실행 기록부터 여세요. 승인은 빼야 하고, 여기서는 컨테이너가 격리를 대신합니다.
2. 아직 모릅니다. 한 문제 차이는 다시 돌리면 뒤집힐 수 있습니다. `-k 3`으로 반복하고, 평균보다 **과제별로 누가 풀었는지**를 보세요.
3. 그 5개에 맞춰졌을 수도 있습니다. 고칠 때 본 과제와 확인할 과제를 나누고, 처음 보는 과제에서도 좋아지는지 확인하세요.

</details>

### 결과를 말할 때 지킬 것

- **"SWE-bench Pro ○○점"이라고 쓰지 마세요.** 쉬운 과제만 골랐고, 인터넷도 열려 있어 공식 조건과 다릅니다. "V2 중 작은 Python 과제 5개, 로컬 실행"처럼 조건을 함께 적으세요.
- 인터넷이 열려 있으니, 실행 기록에서 에이전트가 원본 저장소의 수정 내역을 찾아보지 않았는지 확인하세요.
- 공개 과제라 모델이 정답을 학습했을 수 있습니다. 같은 모델끼리 비교하면 이 영향이 줄지만, 절대 점수는 믿을 수 없습니다.
- 공식 조건에 가깝게 재려면 [V2 안내](https://github.com/scaleapi/SWE-bench_Pro-os/blob/main/v2/README.md#the-locked-protocol)를 따르세요. 인터넷을 막고, 저장한 `model.patch`를 **깨끗한 컨테이너에 다시 적용해 채점**합니다. 유료 클라우드(Modal)가 필요합니다.

### 완료 기준

- [ ] 과제별 결과표가 있다: 통과 여부, 토큰, 시간, 모델, 추론 강도
- [ ] 진 과제마다 원인을 하나로 분류했다: 잘못된 파일을 봄 / 요구사항을 놓침 / 수정이 틀림 / 테스트를 안 함 / 시간 초과 / 연결 문제
- [ ] Claude Code의 실행 기록에서 배울 점을 하나 가져와 적용했고, 고칠 때 보지 않은 과제에서 다시 쟀다
- [ ] `decisions.md`에 "내 에이전트를 쓸 상황"과 "그냥 상용 에이전트를 쓸 상황"을 적었다

---

## 마무리: 나만의 선택 기준

아래는 출발점입니다. 9~10단계의 결과와 직접 겪은 이유로 고쳐 쓰세요.

| 상황 | 먼저 고를 것 | 바꿀 신호 |
|---|---|---|
| 도구를 쓰는 일반적인 에이전트 | `create_agent` | 미들웨어로 흐름을 억지로 비틀기 시작할 때 → LangGraph |
| 순서나 검증을 반드시 지켜야 함 | `StateGraph` + 노드 안의 `create_agent` | 대부분의 노드가 모델 판단에 맡겨질 때 → `create_agent` |
| 파일, 셸, 긴 조사, 작업 위임이 필요함 | `create_deep_agent` | 기본 구성을 대부분 끄고 있을 때 → `create_agent` |
| 어떤 것이든 | LangSmith 추적과 작은 평가 세트 | - |

세 가지는 함께 쓸 수 있습니다. 모두 컴파일된 LangGraph 그래프를 돌려주므로, 7단계처럼 하나를 다른 것의 노드로 넣으면 됩니다.

문서: [제품 비교](https://docs.langchain.com/oss/python/concepts/products)

## 예전 자료를 볼 때

| 보이면 | 지금은 |
|---|---|
| `langgraph.prebuilt.create_react_agent` | `langchain.agents.create_agent` |
| `pre_model_hook`, `post_model_hook` | `before_model`, `after_model` 미들웨어 |
| `LLMChain`, `ConversationChain` | `langchain-classic`으로 이동 |
| `langgraph-supervisor` | 서브에이전트를 도구로 감싸기 |

문서: [LangChain v1 마이그레이션](https://docs.langchain.com/oss/python/migrate/langchain-v1)
