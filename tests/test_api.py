"""api 层测试：URL 校验（分享文案提取）与解析错误中文化。"""

from __future__ import annotations

import unittest
from unittest import mock

from fastapi import HTTPException

from boliu import api


class ValidatedUrlTest(unittest.TestCase):
    def test_share_text_extracts_bilibili_url(self):
        url = api._validated_url("【标题】https://www.bilibili.com/video/BV1xx411c7mD?vd_source=x 分享给你")
        self.assertTrue(url.startswith("https://www.bilibili.com/video/"))

    def test_rejects_other_site(self):
        with self.assertRaises(HTTPException) as ctx:
            api._validated_url("https://example.com/video/1")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_rejects_ip_literal(self):
        with self.assertRaises(HTTPException):
            api._validated_url("https://127.0.0.1/video")


class DownloadBodyTest(unittest.TestCase):
    def test_audio_fields_passed_through(self):
        body = api.DownloadBody(
            url="https://www.bilibili.com/video/BV1xx411c7mD",
            selector="bestaudio/best",
            quality_label="仅音频 · MP3 320k",
            audio_only=True,
            audio_quality=320,
        )
        with mock.patch.object(api.manager, "create", return_value={"id": "t1"}) as create:
            result = api.create_download(body)
        self.assertEqual(result["task"]["id"], "t1")
        self.assertTrue(create.call_args.kwargs["audio_only"])
        self.assertEqual(create.call_args.kwargs["audio_quality"], 320)


class ParseErrorTest(unittest.TestCase):
    def test_error_message_translated(self):
        body = api.ParseBody(url="https://www.youtube.com/watch?v=abc")
        with mock.patch.object(api.auth, "cookiefile_for_host", return_value=None), \
             mock.patch.object(api.resolver, "parse",
                               side_effect=Exception("ERROR: Video unavailable")):
            with self.assertRaises(HTTPException) as ctx:
                api.parse(body)
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertIn("视频不可用", ctx.exception.detail)
        self.assertNotIn("Video unavailable", ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()