import unittest

from boliu.netcheck import parse_proxy_server


class ParseProxyServerTest(unittest.TestCase):
    def test_bare_host_port(self):
        self.assertEqual(parse_proxy_server("127.0.0.1:7897"), "http://127.0.0.1:7897")

    def test_per_protocol_prefers_https(self):
        raw = "http=1.2.3.4:80;https=5.6.7.8:443;ftp=9.9.9.9:21"
        self.assertEqual(parse_proxy_server(raw), "http://5.6.7.8:443")

    def test_per_protocol_http_only(self):
        self.assertEqual(parse_proxy_server("http=1.2.3.4:80"), "http://1.2.3.4:80")

    def test_socks_scheme_kept(self):
        self.assertEqual(parse_proxy_server("socks5://127.0.0.1:1080"), "socks5://127.0.0.1:1080")

    def test_invalid(self):
        self.assertIsNone(parse_proxy_server(None))
        self.assertIsNone(parse_proxy_server(""))
        self.assertIsNone(parse_proxy_server("<local>"))
        self.assertIsNone(parse_proxy_server("http=;https="))


if __name__ == "__main__":
    unittest.main()
