import os
import sys
import tempfile
import unittest
from pathlib import Path

from boliu import fsbrowse


def _win() -> bool:
    return sys.platform == "win32"


class FsBrowseTest(unittest.TestCase):
    def test_list_dirs_empty_returns_common_dirs(self):
        r = fsbrowse.list_dirs("")
        if _win():
            # 盘符枚举只在 Windows 有意义
            self.assertTrue(any(d.endswith(":\\") for d in r["dirs"]))
        else:
            # 非 Windows 无盘符概念，目录列表为空但结构完整
            self.assertEqual(r["dirs"], [])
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
        r = fsbrowse.list_dirs(r"C:\__no_such_dir_9x__" if _win() else "/__no_such_dir_9x__")
        self.assertEqual(r["dirs"], [])
        self.assertTrue(r["error"])

    @unittest.skipUnless(_win(), "盘符根目录仅 Windows")
    def test_drive_root_parent_none(self):
        r = fsbrowse.list_dirs("C:\\")
        self.assertIsNone(r["parent"])


if __name__ == "__main__":
    unittest.main()
