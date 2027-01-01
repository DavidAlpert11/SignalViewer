"""The last answers worked out, kept for requests that come at once.

An `OrderedDict` used as such a memory by itself fails when two ask together: one finds a key, the other puts it out as the
oldest, and moving it to the end raises (a 500 on the screen). Everything here is done under one lock."""
import threading
from collections import OrderedDict
from typing import Any, Callable, Dict, Hashable, List


class Recent:
    def __init__(self, most: int):
        self.most = most
        self._items: "OrderedDict[Hashable, Any]" = OrderedDict()
        self._lock = threading.Lock()
        self._making: Dict[Hashable, Any] = {}

    def once(self, key: Hashable, work: Callable[[], Any], good: Callable[[Any], bool] = lambda value: True) -> Any:
        """The value kept, else `work()`'s - worked out once for all who ask for it at the same moment (for what takes seconds).
        good: whether the kept one still stands. What `work` raises is raised to its asker, and the next one tries again."""
        got = self.get(key)
        if got is not None and good(got):
            return got
        with self._lock:
            one = self._making.setdefault(key, threading.Lock())
        try:
            with one:
                got = self.get(key)
                if got is None or not good(got):
                    got = work()
                    self.put(key, got)
        finally:
            with self._lock:
                self._making.pop(key, None)
        return got

    def get(self, key: Hashable) -> Any:
        """None: not kept."""
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key: Hashable, value: Any) -> List[Any]:
        """Keep it; what was let go to make room (for whoever has something of it to remove)."""
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            return [self._items.popitem(last=False)[1] for _ in range(len(self._items) - self.most)]

    def values(self) -> List[Any]:
        with self._lock:
            return list(self._items.values())

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        return len(self._items)
