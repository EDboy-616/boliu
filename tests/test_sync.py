"""sync 模块测试：流信息探测解析与音画校准阈值逻辑。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from boliu import sync


class ProbeOffsetTest(unittest.TestCase):
    def test_offset_value(self):
        streams = [
            {"codec_type": "video", "start_time": "0.500"},
            {"codec_type": "audio", "start_time": "0.000"},
        ]
        with mock.patch.object(sync, "_probe_streams", return_value=streams):
            self.assertAlmostEqual(sync.probe_av_offset(Path("x.mp4")), 0.5)

    def test_missing_audio_returns_none(self):
        streams = [{"codec_type": "video", "start_time": "0.5"}]
        with mock.patch.object(sync, "_probe_streams", return_value=streams):
            self.assertIsNone(sync.probe_av_offset(Path("x.mp4")))


class ProbeStreamsTest(unittest.TestCase):
    def test_ffprobe_json_path(self):
        proc = SimpleNamespace(returncode=0, stdout='{"streams": [{"codec_type": "video"}]}')
        with mock.patch.object(sync, "_exe", return_value="ffprobe.exe"), \
             mock.patch.object(sync.subprocess, "run", return_value=proc):
            streams = sync._probe_streams(Path("x.mp4"))
        self.assertEqual(streams, [{"codec_type": "video"}])

    def test_ffmpeg_stderr_fallback(self):
        stderr = (
            "Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'x.mp4':\n"
            "  Duration: 00:01:00.00, start: 0.000000, bitrate: 500 kb/s\n"
            "  Stream #0:0(und): Video: h264 (High), yuv420p, 640x360, 25 fps\n"
            "  Stream #0:1(und): Audio: aac (LC), 44100 Hz, stereo, fltp\n"
        )
        proc = SimpleNamespace(returncode=1, stdout="", stderr=stderr)
        with mock.patch.object(sync, "_exe", return_value="ffmpeg.exe"), \
             mock.patch.object(sync.subprocess, "run", return_value=proc):
            streams = sync._probe_streams(Path("x.mp4"))
        self.assertEqual([s["codec_type"] for s in streams], ["video", "audio"])


class FixOffsetTest(unittest.TestCase):
    def test_below_threshold_skips_rewrap(self):
        with mock.patch.object(sync, "probe_av_offset", return_value=0.05), \
             mock.patch.object(sync.subprocess, "run") as run:
            result = sync.fix_av_offset(Path("x.mp4"))
        self.assertEqual(result, {"offset": 0.05, "fixed": False})
        self.assertFalse(run.called)

    def test_above_threshold_rewraps(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "a.mp4"
            target.write_bytes(b"orig")

            def fake_run(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"fixed")
                return SimpleNamespace(returncode=0)

            with mock.patch.object(sync, "probe_av_offset", return_value=0.5), \
                 mock.patch.object(sync, "_exe", return_value="ffmpeg"), \
                 mock.patch.object(sync.subprocess, "run", side_effect=fake_run):
                result = sync.fix_av_offset(target)
            self.assertTrue(result["fixed"])
            self.assertEqual(target.read_bytes(), b"fixed")


if __name__ == "__main__":
    unittest.main()