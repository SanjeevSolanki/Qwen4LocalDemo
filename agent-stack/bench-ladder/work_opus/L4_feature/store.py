from models import Item
class Store:
    def __init__(self):
        self._items = {}
    def add(self, item: Item):
        self._items[item.name] = item
    def get(self, name):
        return self._items.get(name)
    def all(self):
        return list(self._items.values())
    def search(self, query):
        q = query.lower()
        matches = [
            it for it in self._items.values()
            if q in it.name.lower() or any(q in str(t).lower() for t in it.tags)
        ]
        return sorted(matches, key=lambda it: it.name)
