import tempfile
import unittest
from pathlib import Path

from boliu import fsbrowse


class FsBrowseTest(unittest.TestCase):
    def test_list_dirs_empty_returns_drives_and_common(self):
        r = fsbrowse.list_dirs("")
        self.assertTrue(any(d.startswith("C:") for d in r["dirs"]))
        self.assertIn("home", r)
        self.assertIn("desktop", r)
        self.assertIn("downloads", r)

    def test_list_dirs_subdirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "电影").mkdir()
            (Path(tmp) / "剧集").mkdir()
            (Path(tmp) / "file.txt").write_text("x")
            r = fsbrowse.list_dirs(tmp)
            self.assertEqual(r["dirs"], ["剧集", "电影"])  # 按码点排序，文件被过滤
            self.assertEqual(r["path"], str(Path(tmp)))

    def test_list_dirs_missing(self):
        r = fsbrowse.list_dirs(r"C:\__no_such_dir_9x__")
        self.assertEqual(r["dirs"], [])
        self.assertTrue(r["error"])

    def test_drive_root_parent_none(self):
        r = fsbrowse.list_dirs("C:\\")
        self.assertIsNone(r["parent"])


if __name__ == "__main__":
    unittest.main()
