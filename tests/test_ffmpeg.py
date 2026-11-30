"""ffmpeg 探测测试：PATH → 常见安装位置 → imageio-ffmpeg 内置的优先级与降级。"""

from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from boliu import ffmpeg


def _fake_imageio(exe: str | None):
    mod = types.ModuleType("imageio_ffmpeg")
    if exe is None:
        def _boom():
            raise RuntimeError("no binary")

        mod.get_ffmpeg_exe = _boom
    else:
        mod.get_ffmpeg_exe = lambda: exe
    return mod


class LocateFfmpegTest(unittest.TestCase):
    def test_path_wins(self):
        with mock.patch.object(ffmpeg.shutil, "which", return_value=r"C:\bin\ffmpeg.exe"):
            self.assertEqual(ffmpeg.locate_ffmpeg(), r"C:\bin\ffmpeg.exe")

    def test_fallback_file_wins_over_imageio(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "ffmpeg.exe"
            exe.write_bytes(b"x")
            with mock.patch.object(ffmpeg.shutil, "which", return_value=None), \
                 mock.patch.object(ffmpeg, "_FALLBACKS", [exe]), \
                 mock.patch.dict(sys.modules, {"imageio_ffmpeg": _fake_imageio(r"C:\img\ffmpeg.exe")}):
                self.assertEqual(ffmpeg.locate_ffmpeg(), str(exe))

    def test_imageio_fallback(self):
        with mock.patch.object(ffmpeg.shutil, "which", return_value=None), \
             mock.patch.object(ffmpeg, "_FALLBACKS", []), \
             mock.patch.dict(sys.modules, {"imageio_ffmpeg": _fake_imageio(r"C:\img\ffmpeg.exe")}):
            self.assertEqual(ffmpeg.locate_ffmpeg(), r"C:\img\ffmpeg.exe")

    def test_nothing_found(self):
        with mock.patch.object(ffmpeg.shutil, "which", return_value=None), \
             mock.patch.object(ffmpeg, "_FALLBACKS", []), \
             mock.patch.dict(sys.modules, {"imageio_ffmpeg": _fake_imageio(None)}):
            self.assertIsNone(ffmpeg.locate_ffmpeg())


class LocateFfprobeTest(unittest.TestCase):
    def test_path_wins(self):
        with mock.patch.object(ffmpeg.shutil, "which", return_value=r"C:\bin\ffprobe.exe"):
            self.assertEqual(ffmpeg.locate_ffprobe(), r"C:\bin\ffprobe.exe")

    def test_sibling_of_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "ffmpeg.exe"
            base.write_bytes(b"x")
            probe = Path(td) / "ffprobe.exe"
            probe.write_bytes(b"x")
            with mock.patch.object(ffmpeg.shutil, "which", return_value=None), \
                 mock.patch.object(ffmpeg, "_FALLBACKS", [base]):
                self.assertEqual(ffmpeg.locate_ffprobe(), str(probe))

    def test_none_when_missing(self):
        with mock.patch.object(ffmpeg.shutil, "which", return_value=None), \
             mock.patch.object(ffmpeg, "_FALLBACKS", []):
            self.assertIsNone(ffmpeg.locate_ffprobe())


if __name__ == "__main__":
    unittest.main()