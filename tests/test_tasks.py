"""tasks 模块测试：错误翻译与取消语义（全部离线，不触网）。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from boliu import tasks

BILI_URL = "https://www.bilibili.com/video/BV1xx411c7mD"


class _DeferredPool:
    """把 submit 捕获下来不执行，便于手工控制任务何时真正开跑。"""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def submit(self, fn, *args):
        self.calls.append((fn, args))
        return mock.Mock()

    def shutdown(self, wait: bool = True) -> None:
        pass


class FriendlyErrorTest(unittest.TestCase):
    def test_ffmpeg_missing(self):
        self.assertIn("ffmpeg", tasks._friendly_error("ERROR: ffmpeg is not installed"))

    def test_video_unavailable(self):
        self.assertIn("视频不可用", tasks._friendly_error("This video is unavailable"))
        self.assertIn("视频不可用", tasks._friendly_error("Video unavailable"))

    def test_bot_check(self):
        self.assertIn("登录验证", tasks._friendly_error("Sign in to confirm you're not a bot"))

    def test_site_changed(self):
        self.assertIn("yt-dlp", tasks._friendly_error("Unable to extract initial state"))

    def test_403_forbidden_mentions_node_hint(self):
        self.assertIn("403", tasks._friendly_error("unable to download video data: HTTP Error 403: Forbidden"))
        self.assertIn("节点", tasks._friendly_error("unable to download video data: HTTP Error 403: Forbidden"))
        self.assertIn("登录管理", tasks._friendly_error("unable to download video data: HTTP Error 403: Forbidden"))

    def test_unknown_message_passthrough(self):
        self.assertEqual(tasks._friendly_error("something odd"), "something odd")


class CancelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.manager = tasks.TaskManager()
        self.pool = _DeferredPool()
        self.manager._pool = self.pool

    def _create(self, **kwargs) -> str:
        task = self.manager.create(BILI_URL, "30016+bestaudio/30016", "360p", self.tmp.name, **kwargs)
        return task["id"]

    def _task(self, task_id: str) -> dict:
        return next(t for t in self.manager.list() if t["id"] == task_id)

    def test_cancel_queued_never_runs_download(self):
        task_id = self._create()
        self.assertTrue(self.manager.cancel(task_id))
        fn, args = self.pool.calls[0]
        with mock.patch.object(tasks.history, "add") as add:
            fn(*args)
        task = self._task(task_id)
        self.assertEqual(task["status"], "cancelled")
        self.assertIsNone(task["error"])
        self.assertEqual(add.call_args.args[5], "cancelled")
        self.assertEqual(add.call_args.args[2], "bilibili")

    def test_cancel_after_download_removes_output(self):
        task_id = self._create()
        out = Path(self.tmp.name) / "video.mp4"
        out.write_bytes(b"data")
        manager = self.manager

        class FakeYDL:
            def __init__(self, opts):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def extract_info(self, url, download=True):
                # 模拟下载/合并完成后、校准开始前用户点了取消
                manager._cancels.add(task_id)
                return {"title": "测试视频", "requested_downloads": [{"filepath": str(out)}]}

            @staticmethod
            def sanitize_info(info):
                return info

        fn, args = self.pool.calls[0]
        with mock.patch.object(tasks.yt_dlp, "YoutubeDL", FakeYDL), \
             mock.patch.object(tasks.sync, "fix_av_offset") as sync_mock, \
             mock.patch.object(tasks.history, "add") as add, \
             mock.patch.object(tasks.auth, "cookiefile_for_host", return_value=None), \
             mock.patch.object(tasks.netcheck, "system_proxy", return_value=None), \
             mock.patch.object(tasks, "_locate_ffmpeg", return_value=None):
            fn(*args)
        self.assertFalse(out.exists(), "取消后应删除已产出的文件")
        self.assertFalse(sync_mock.called, "已取消的任务不应再进入音画校准")
        task = self._task(task_id)
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(task["title"], "测试视频")
        self.assertEqual(add.call_args.args[5], "cancelled")

    def test_audio_only_downloads_mp3(self):
        task_id = self._create(audio_only=True, audio_quality=320)
        out = Path(self.tmp.name) / "video.mp3"
        base = Path(self.tmp.name) / "video.webm"
        captured: dict = {}

        class FakeYDL:
            def __init__(self, opts):
                captured.update(opts)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def extract_info(self, url, download=True):
                out.write_bytes(b"mp3-data")
                return {"title": "测试音频", "requested_downloads": []}

            def prepare_filename(self, info):
                return str(base)

            @staticmethod
            def sanitize_info(info):
                return info

        fn, args = self.pool.calls[0]
        with mock.patch.object(tasks.yt_dlp, "YoutubeDL", FakeYDL), \
             mock.patch.object(tasks.sync, "fix_av_offset") as sync_mock, \
             mock.patch.object(tasks.history, "add") as add, \
             mock.patch.object(tasks.auth, "cookiefile_for_host", return_value=None), \
             mock.patch.object(tasks.netcheck, "system_proxy", return_value=None), \
             mock.patch.object(tasks, "_locate_ffmpeg", return_value=None):
            fn(*args)
        self.assertEqual(captured["format"], "bestaudio/best")
        self.assertNotIn("merge_output_format", captured)
        self.assertEqual(captured["postprocessors"][0]["preferredcodec"], "mp3")
        self.assertEqual(captured["postprocessors"][0]["preferredquality"], "320")
        self.assertFalse(sync_mock.called, "仅音频任务不应做音画校准")
        task = self._task(task_id)
        self.assertEqual(task["status"], "done")
        self.assertTrue(task["audio_only"])
        self.assertTrue(task["filename"].endswith(".mp3"))
        self.assertEqual(add.call_args.args[5], "done")
        self.assertTrue(add.call_args.kwargs["filename"].endswith(".mp3"))

    def test_cancel_terminal_task_returns_false(self):
        task_id = self._create()
        with self.manager._lock:
            self.manager._tasks[task_id]["status"] = "done"
        self.assertFalse(self.manager.cancel(task_id))


if __name__ == "__main__":
    unittest.main()