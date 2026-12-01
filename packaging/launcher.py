"""PyInstaller 打包入口。

与 `python -m boliu.main` 等价；额外做顶层异常兜底：
打包后是无控制台窗口，启动失败如果静默退出，用户只会看到"双击没反应"。
这里把 traceback 落盘并弹中文提示，至少让用户能反馈、能自己看日志。
"""

from __future__ import annotations

import ctypes
import sys
import traceback


def _show_error(message: str) -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.MessageBoxW(None, message, "boliu 启动失败", 0x10)
    except Exception:
        pass


def main() -> None:
    try:
        from boliu.main import run

        run()
    except SystemExit:
        raise
    except Exception:
        detail = traceback.format_exc()
        try:
            from boliu import config

            config.ensure_dirs()
            (config.DATA_DIR / "startup-error.log").write_text(detail, "utf-8")
        except Exception:
            pass
        _show_error(
            "boliu 启动失败。\n\n"
            "详情已写入 data\\startup-error.log。\n\n"
            + detail[-1200:]
        )


if __name__ == "__main__":
    main()
