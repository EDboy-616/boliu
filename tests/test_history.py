import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boliu import history


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(history.config, "HISTORY_FILE", Path(self.tmp.name) / "history.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_add_and_list(self):
        history.add("https://www.bilibili.com/video/BV1x", "标题", "bilibili", "30016+bestaudio/30016", "360p", "done",
                    filename=r"C:\x\a.mp4", size=100)
        entries = history.entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "标题")
        self.assertEqual(entries[0]["platform"], "bilibili")
        self.assertIsNotNone(entries[0]["finished"])

    def test_dedupe_same_filename(self):
        history.add("u", "t", "youtube", "s", "1080p", "done", filename="x.mp4", size=1)
        history.add("u", "t", "youtube", "s", "2160p", "done", filename="x.mp4", size=2)
        entries = history.entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["size"], 2)
        self.assertEqual(entries[0]["quality_label"], "2160p")

    def test_remove_and_clear(self):
        e = history.add("u", "t", "bilibili", None, None, "error", error="超时")
        self.assertTrue(history.remove(e["id"]))
        self.assertFalse(history.remove(e["id"]))
        history.add("u2", "t2", "bilibili", None, None, "cancelled")
        self.assertEqual(history.clear(), 1)
        self.assertEqual(history.entries(), [])

    def test_delete_file_and_save_as(self):
        f = Path(self.tmp.name) / "v.mp4"
        f.write_bytes(b"video")
        e = history.add("u", "t", "youtube", None, None, "done", filename=str(f), size=5)
        dest = Path(self.tmp.name) / "dest"
        r = history.save_as(e["id"], str(dest))
        self.assertTrue(r["ok"])
        self.assertTrue((dest / "v.mp4").exists())
        r2 = history.delete_file(e["id"])
        self.assertTrue(r2["ok"])
        self.assertFalse(f.exists())
        self.assertEqual(history.entries(), [])

    def test_save_as_missing_file(self):
        e = history.add("u", "t", "youtube", None, None, "done", filename=r"C:\nope\missing.mp4")
        r = history.save_as(e["id"], self.tmp.name)
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
