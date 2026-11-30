"""auth 模块测试：YouTube 域名过滤与 cookies 文本导入校验（不写真实数据目录）。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boliu import auth

YT_LINE = ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tSID\tabc123\n"
PREF_LINE = ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tPREF\ttz=Asia/Shanghai\n"


class YoutubeDomainTest(unittest.TestCase):
    def test_accepts_youtube_domains(self):
        self.assertTrue(auth._is_youtube_domain("youtube.com"))
        self.assertTrue(auth._is_youtube_domain(".youtube.com"))
        self.assertTrue(auth._is_youtube_domain("www.youtube.com"))

    def test_rejects_lookalike(self):
        self.assertFalse(auth._is_youtube_domain("notyoutube.com"))
        self.assertFalse(auth._is_youtube_domain("youtube.com.evil.cn"))
        self.assertFalse(auth._is_youtube_domain(""))


class ImportCookiesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patches = [
            mock.patch.object(auth, "ACCOUNTS_DIR", Path(self.tmp.name) / "accounts"),
            mock.patch.object(auth, "ACCOUNTS_FILE", Path(self.tmp.name) / "accounts.json"),
            mock.patch.object(auth.config, "ensure_dirs"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_rejects_empty(self):
        with self.assertRaises(ValueError):
            auth.import_youtube_cookies("   ")

    def test_rejects_non_youtube_cookie(self):
        with self.assertRaises(ValueError):
            auth.import_youtube_cookies(".example.com\tTRUE\t/\tTRUE\t1900000000\tSID\tabc\n")

    def test_rejects_anonymous_cookie(self):
        with self.assertRaises(ValueError) as ctx:
            auth.import_youtube_cookies(PREF_LINE)
        self.assertIn("登录态", str(ctx.exception))

    def test_import_saves_new_account(self):
        account = auth.import_youtube_cookies(YT_LINE)
        self.assertTrue(account["active"])
        cookie_file = Path(self.tmp.name) / "accounts" / f"youtube.{account['id']}.cookies.txt"
        self.assertTrue(cookie_file.exists())
        self.assertIn("SID", cookie_file.read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()