from todo import TodoList


def make_list():
    todos = TodoList()
    todos.add("빨래", priority=3)
    todos.add("배포", priority=1)
    todos.add("리뷰", priority=2)
    return todos


def test_pending_excludes_completed():
    todos = make_list()
    todos.complete("배포")
    assert [t["title"] for t in todos.pending()] == ["빨래", "리뷰"]


def test_top_returns_n_items():
    assert [t["title"] for t in make_list().top(2)] == ["배포", "리뷰"]
