"""In-memory fake async database for unit/API tests (not a real MongoDB instance)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


class _UpdateResult:
    def __init__(self, modified_count: int) -> None:
        self.modified_count = modified_count


class _DeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


def _matches(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    return all(doc.get(key) == val for key, val in filt.items())


class FakeCollection:
    """In-memory async collection implementing the subset of Motor used by AURA."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []
        self.indexes: list[tuple[Any, dict[str, Any]]] = []

    async def create_index(self, keys: Any, **kwargs: Any) -> str:
        self.indexes.append((keys, kwargs))
        return f"{self.name}_idx_{len(self.indexes)}"

    async def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(deepcopy(doc))

    async def find_one(self, filt: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, filt):
                return deepcopy(doc)
        return None

    async def update_one(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
    ) -> _UpdateResult:
        for doc in self.docs:
            if _matches(doc, filt):
                if "$set" in update:
                    for key, val in update["$set"].items():
                        doc[key] = deepcopy(val)
                return _UpdateResult(1)
        if upsert:
            new_doc = deepcopy(filt)
            if "$set" in update:
                for key, val in update["$set"].items():
                    new_doc[key] = deepcopy(val)
            self.docs.append(new_doc)
            return _UpdateResult(1)
        return _UpdateResult(0)

    def find(self, filt: dict[str, Any] | None = None) -> FakeCursor:
        query = filt or {}
        matched = [deepcopy(doc) for doc in self.docs if _matches(doc, query)]
        return FakeCursor(matched)

    async def delete_many(self, filt: dict[str, Any]) -> _DeleteResult:
        before = len(self.docs)
        self.docs = [doc for doc in self.docs if not _matches(doc, filt)]
        return _DeleteResult(before - len(self.docs))

    async def count_documents(self, filt: dict[str, Any]) -> int:
        return sum(1 for doc in self.docs if _matches(doc, filt))


class FakeCursor:
    """In-memory async cursor supporting sort, limit, and to_list."""

    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int = 1) -> FakeCursor:
        reverse = direction < 0
        self._docs.sort(key=lambda d: d.get(key) or "", reverse=reverse)
        return self

    def limit(self, n: int) -> FakeCursor:
        if n >= 0:
            self._docs = self._docs[:n]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is None:
            return deepcopy(self._docs)
        return deepcopy(self._docs[:length])


class FakeDatabase:
    """In-memory async database mapping collection names to FakeCollection."""

    def __init__(self) -> None:
        self._collections: dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection(name)
        return self._collections[name]

    def collection_names(self) -> list[str]:
        return list(self._collections.keys())
