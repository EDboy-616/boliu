"""main 模块测试：端口占用检测（不启动服务、不开浏览器）。"""

from __future__ import annotations

import socket
import unittest
from unittest import mock

from boliu import main


class PortCheckTest(unittest.TestCase):
    def test_detects_occupied_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen(1)
            port = occupied.getsockname()[1]
            with mock.patch.object(main.config, "PORT", port):
                self.assertTrue(main._port_in_use())

    def test_free_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with mock.patch.object(main.config, "PORT", port):
            self.assertFalse(main._port_in_use())


if __name__ == "__main__":
    unittest.main()