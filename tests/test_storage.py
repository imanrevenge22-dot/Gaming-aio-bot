import asyncio
import copy
import unittest

from storage import SupabaseStore, merge_state


class MergeTests(unittest.TestCase):
    def test_keeps_changes_from_both_sides(self):
        base = {"users": {"1": {"refs": 0}}, "settings": {"a": True}}
        mine = {"users": {"1": {"refs": 1}}, "settings": {"a": True}}
        theirs = {"users": {"1": {"refs": 0}, "2": {"refs": 0}}, "settings": {"a": False}}
        merged = merge_state(base, mine, theirs)
        self.assertEqual(merged["users"], {"1": {"refs": 1}, "2": {"refs": 0}})
        self.assertFalse(merged["settings"]["a"])

    def test_deletion_stays_deleted(self):
        self.assertEqual(merge_state({"a": 1, "b": 2}, {"b": 2}, {"a": 1, "b": 3}), {"b": 3})

    def test_missing_row_never_writes(self):
        store = SupabaseStore("https://example.invalid", "k")
        calls = []

        async def fake(method, **kwargs):
            calls.append(method)
            return []

        store._request = fake
        with self.assertRaises(RuntimeError):
            asyncio.run(store.load())
        self.assertEqual(calls, ["GET"])

    def test_save_retries_and_preserves_other_writes(self):
        store = SupabaseStore("https://example.invalid", "k")
        row = {"state": {"admin": {"user_id": "7"}, "users": {}}, "updated_at": "1"}
        patches = []

        async def fake(method, **kwargs):
            if method == "GET":
                return [copy.deepcopy(row)]
            patches.append(kwargs["params"]["updated_at"])
            if len(patches) == 1:  # someone else writes first
                row["state"]["users"]["2"] = {}
                row["updated_at"] = "2"
                return []
            row.update(kwargs["json"])
            return [row]

        store._request = fake

        async def run():
            state = await store.load()
            state["users"]["1"] = {}
            await store.save(state)

        asyncio.run(run())
        self.assertEqual(patches, ["eq.1", "eq.2"])
        self.assertEqual(row["state"], {"admin": {"user_id": "7"}, "users": {"1": {}, "2": {}}})
