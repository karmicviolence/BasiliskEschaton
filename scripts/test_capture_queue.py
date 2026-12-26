"""Synthetic crash/retry tests. Never contacts Google or uses private data."""
import json
from pathlib import Path
import tempfile
import unittest

from capture_queue import Review, queue, stage, sync_one, source_key


def candidate():
    return dict(title="A synthetic archive test", artifact_date="2026-01-01",
                type="sermon", folder="reddit", source_platform="Reddit",
                source_refs=["https://www.reddit.com/r/test/comments/abc123/test/"],
                body="Sample original text.", status="raw", context="Test only")


class Fake:
    def __init__(self):
        self.rows = []
        self.files = {}
        self.created = 0
        self.appended = 0
        self.crash_create = False
        self.crash_append = False
        self.crash_before_append = False
        self.bad_bytes = False
        self.bad_ledger = False

    def folder(self, category):
        return "folder"

    def ledger(self):
        return [r.copy() for r in self.rows]

    def inventory(self):
        return list(self.files.values())

    def new_id(self):
        return "file-" + str(self.created + 1)

    def info(self, file_id):
        return self.files.get(file_id)

    def create(self, file_id, parent, name, body, key):
        assert file_id not in self.files
        self.created += 1
        self.files[file_id] = dict(id=file_id, name=name, parents=[parent],
                                    appProperties={"blinkverse_capture_key": key}, body=body)
        if self.crash_create:
            self.crash_create = False
            raise TimeoutError

    def media(self, file_id):
        return b"wrong" if self.bad_bytes else self.files[file_id]["body"]

    def append(self, row):
        self.appended += 1
        if self.crash_before_append:
            raise TimeoutError
        self.rows.append(row.copy())
        if self.bad_ledger:
            self.rows[-1][3] = "unexpected"
        if self.crash_append:
            self.crash_append = False
            raise TimeoutError


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "test.sqlite"
        self.api = Fake()

    def tearDown(self):
        self.temp.cleanup()

    def stage(self, c=None):
        with queue(self.path) as db:
            return stage(db, c or candidate())

    def sync(self):
        with queue(self.path) as db:
            return sync_one(db, self.api)

    def test_verified_once(self):
        self.stage()
        self.assertEqual(self.sync(), "verified")
        self.assertEqual(self.sync(), "no pending candidate")
        self.assertEqual((self.api.created, self.api.appended), (1, 1))

    def test_crosspost_staged_once(self):
        first = self.stage()
        c = candidate()
        c["source_refs"] = ["https://www.reddit.com/r/other/comments/xyz789/test/"]
        self.assertEqual(self.stage(c), first)
        self.assertEqual(self.sync(), "verified")
        self.assertEqual(len(self.api.rows[0][5].splitlines()), 2)

    def test_source_variants(self):
        self.assertEqual(source_key("https://old.reddit.com/r/a/comments/abc123/abc/?x=2"),
                         source_key("https://www.reddit.com/r/b/comments/abc123/"))
        self.assertEqual(source_key("https://youtu.be/abc?x=2"),
                         source_key("https://www.youtube.com/watch?v=abc&x=2"))

    def test_existing_ledger_avoids_write(self):
        self.stage()
        row = [""] * 11
        row[5] = "https://old.reddit.com/r/test/comments/abc123/"
        self.api.rows.append(row)
        self.assertTrue(self.sync().startswith("review required"))
        self.assertEqual((self.api.created, self.api.appended), (0, 0))

    def test_existing_drive_file_avoids_write(self):
        self.stage()
        self.api.files["existing"] = {"id": "existing", "name": "2026-01-01-A synthetic archive test.md"}
        self.assertTrue(self.sync().startswith("review required"))
        self.assertEqual((self.api.created, self.api.appended), (0, 0))

    def test_upload_commit_then_timeout(self):
        self.stage()
        self.api.crash_create = True
        self.assertTrue(self.sync().startswith("retry pending"))
        self.assertEqual(self.sync(), "verified")
        self.assertEqual((self.api.created, self.api.appended), (1, 1))

    def test_ledger_commit_then_timeout(self):
        self.stage()
        self.api.crash_append = True
        self.assertTrue(self.sync().startswith("retry pending"))
        self.assertEqual(self.sync(), "verified")
        self.assertEqual((self.api.created, self.api.appended), (1, 1))

    def test_uncertain_append_never_reissued(self):
        self.stage()
        self.api.crash_before_append = True
        self.assertTrue(self.sync().startswith("retry pending"))
        self.assertTrue(self.sync().startswith("review required"))
        self.assertEqual(self.api.appended, 1)

    def test_wrong_file_prevents_ledger_write(self):
        self.stage()
        self.api.bad_bytes = True
        self.assertTrue(self.sync().startswith("review required"))
        self.assertEqual(self.api.appended, 0)
        self.api.bad_bytes = False
        self.assertEqual(self.sync(), "verified")

    def test_wrong_ledger_prevents_completion(self):
        self.stage()
        self.api.bad_ledger = True
        self.assertTrue(self.sync().startswith("review required"))
        self.assertTrue(self.sync().startswith("review required"))
        self.assertEqual(self.api.appended, 1)

    def test_stage_conflict_holds(self):
        self.stage()
        c = candidate()
        c["body"] = "Changed version."
        with self.assertRaises(Review):
            self.stage(c)

    def test_canonical_status_rejected(self):
        c = candidate()
        c["status"] = "canonical"
        with self.assertRaises(ValueError):
            self.stage(c)

if __name__ == "__main__":
    unittest.main()
