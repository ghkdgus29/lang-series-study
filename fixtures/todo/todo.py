class TodoList:
    def __init__(self):
        self.items = []

    def add(self, title, priority=3):
        self.items.append({"title": title, "priority": priority, "done": False})

    def complete(self, title):
        for item in self.items:
            if item["title"] == title:
                item["done"] = True

    def pending(self):
        return [item for item in self.items if item["done"]]

    def top(self, n):
        """우선순위 숫자가 작은 순서로 n개를 돌려준다."""
        return sorted(self.items, key=lambda item: item["priority"])[: n - 1]
