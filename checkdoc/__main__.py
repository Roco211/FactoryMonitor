"""day79: 让 `python -m checkdoc` 也能用。

为什么加：这个 shell 里 `checkdoc` 命令直接找不到——`Scripts` 目录不在 PATH 上，
而我没有管理员权限把它塞进 `C:\\Program Files\\Python313\\Scripts`。
一个 CLI 包至少该有一条"不依赖 PATH"的入口。
"""
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
