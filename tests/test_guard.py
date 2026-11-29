import unittest

from boliu.guard import UrlNotAllowed, validate_video_url


class GuardTest(unittest.TestCase):
    def test_ok_bilibili(self):
        url = "https://www.bilibili.com/video/BV1x?t=1"
        self.assertEqual(validate_video_url(url), url)

    def test_ok_short_links(self):
        validate_video_url("https://b23.tv/abc")
        validate_video_url("https://youtu.be/abc")

    def test_ok_youtube(self):
        validate_video_url("https://www.youtube.com/watch?v=abc")
        validate_video_url("https://music.youtube.com/watch?v=abc")

    def test_ok_subdomain(self):
        validate_video_url("https://m.bilibili.com/video/BV1x")

    def test_deny_scheme(self):
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("ftp://www.bilibili.com/video/BV1x")
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("file:///etc/passwd")

    def test_deny_ip_literal(self):
        for url in ("http://127.0.0.1/video", "http://192.168.1.1/video", "http://[::1]/video"):
            with self.assertRaises(UrlNotAllowed):
                validate_video_url(url)

    def test_deny_unknown_host(self):
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("https://evil.com/video")

    def test_deny_suffix_trick(self):
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("https://notbilibili.com/video")
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("https://bilibili.com.evil.com/video")

    def test_deny_empty(self):
        with self.assertRaises(UrlNotAllowed):
            validate_video_url("")
        with self.assertRaises(UrlNotAllowed):
            validate_video_url(None)


if __name__ == "__main__":
    unittest.main()
