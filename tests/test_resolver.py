import unittest

from boliu.resolver import _codec_label, _qualities


def fmt(fid, height, fps=None, note=None, vcodec="avc1.640028", tbr=0, size=0):
    d = {"format_id": fid, "height": height, "vcodec": vcodec, "tbr": tbr, "filesize": size}
    if fps:
        d["fps"] = fps
    if note:
        d["format_note"] = note
    return d


class QualitiesTest(unittest.TestCase):
    def test_bili_labels_and_order(self):
        info = {
            "extractor_key": "BiliBili",
            "formats": [
                fmt("16", 360, note="360P 清晰"),
                fmt("80", 1080, note="1080P 高清"),
                fmt("112", 1080, note="1080P 高码率", tbr=3000),
                fmt("116", 1080, note="1080P60", fps=60),
                {"format_id": "30280", "vcodec": "none", "tbr": 320},  # 音频流应被过滤
            ],
        }
        qs = _qualities(info)
        labels = [q["label"] for q in qs]
        self.assertIn("1080P 高码率", labels)
        self.assertIn("1080P60", labels)
        self.assertTrue(all(q["height"] > 0 for q in qs))
        heights = [q["height"] for q in qs]
        self.assertEqual(heights, sorted(heights, reverse=True))

    def test_bili_dedupe_takes_highest_tbr(self):
        info = {
            "extractor_key": "BiliBili",
            "formats": [
                fmt("80", 1080, note="1080P 高清", tbr=2000),
                fmt("80x", 1080, note="1080P 高清", tbr=2500),
            ],
        }
        qs = _qualities(info)
        self.assertEqual(len(qs), 1)
        self.assertEqual(qs[0]["tbr"], 2500)

    def test_youtube_dedupe_and_selector(self):
        info = {
            "extractor_key": "Youtube",
            "formats": [
                fmt("137", 1080, vcodec="avc1.640028", tbr=4000),
                fmt("625", 1080, vcodec="vp09.00.50.08", tbr=3000),
                fmt("299", 1080, fps=60, vcodec="avc1.64002a", tbr=5000),
            ],
        }
        qs = _qualities(info)
        # YouTube 按 (height, fps) 去重：1080p30 与 1080p60 两个档位，编码不区分
        self.assertEqual(len(qs), 2)
        labels = [q["label"] for q in qs]
        self.assertIn("1080p", labels)
        self.assertIn("1080p60帧", labels)
        for q in qs:
            self.assertIn("bestvideo[height=1080]", q["selector"])
            self.assertIn("+bestaudio", q["selector"])
            self.assertIn("best[height<=1080]", q["selector"])

    def test_bili_selector_uses_format_id(self):
        info = {
            "extractor_key": "BiliBili",
            "formats": [fmt("80", 1080, note="1080P 高清", tbr=2000)],
        }
        qs = _qualities(info)
        self.assertEqual(qs[0]["selector"], "80+bestaudio/80")

    def test_est_size_video_plus_audio(self):
        info = {
            "extractor_key": "Youtube",
            "duration": 100,
            "formats": [
                fmt("140", 0, vcodec="none", tbr=128),  # 音轨，只参与估算
                fmt("137", 1080, vcodec="avc1.640028", tbr=4000),  # 无精确 filesize
            ],
        }
        qs = _qualities(info)
        self.assertEqual(len(qs), 1)
        # (4000 + 128) kbps × 100s ÷ 8 = 51,600,000 bytes
        self.assertEqual(qs[0]["est_size"], 51600000)

    def test_est_size_prefers_exact_filesize(self):
        info = {
            "extractor_key": "BiliBili",
            "duration": 200,
            "formats": [
                fmt("30280", 0, vcodec="none", tbr=320),
                fmt("30080", 1080, note="1080P 高清", tbr=2000, size=100000000),
            ],
        }
        qs = _qualities(info)
        # 视频 100MB 精确 + 音轨 320kbps×200s÷8 = 8MB
        self.assertEqual(qs[0]["est_size"], 108000000)

    def test_codec_label(self):
        self.assertEqual(_codec_label("avc1.640028"), "H.264")
        self.assertEqual(_codec_label("vp09.00.50.08"), "VP9")
        self.assertEqual(_codec_label("unknown"), "")


if __name__ == "__main__":
    unittest.main()
