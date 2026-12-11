"""docscheck：把"文档里说的"和"代码里能做的"对一遍。

day233 由来：这个月三次被同一类错绊倒（版本 0.1.6 vs 0.1.8、`cases/` 从没提交、
README 链到不存在的目录）。每次都是"碰巧发现"。这个模块只做三件可自动化的事：

1. README/REPRODUCE 里出现的 `checkdoc --xxx`，必须是真的参数。
2. 所有相对链接必须存在。
3. `__version__` 必须能被 pyproject 的 dynamic 读到（即 `__init__` 里有这个属性）。

不做的事：不判断文档是否**说得对**（那需要人），只判断它是不是在说一个不存在的东西。
"""
from __future__ import annotations

import pathlib
import re

FLAG = re.compile(r"(?:^[\s`$|>]*|(?<=[`$|>])\s*)checkdoc\s+(--[a-z][a-z-]*)", re.M)
LINK = re.compile(r"\]\(([^)]+)\)")
DOCS = ("README.md", "REPRODUCE.md", "CASES.md", "README-1page.md")


def known_flags(cli_source: str) -> set[str]:
    # 只认 add_argument("--xxx" 这种，避免把 help 文本里提到的算进来
    return set(re.findall(r'add_argument\(\s*"(--[a-z][a-z-]*)"', cli_source))


def check(root: pathlib.Path) -> list[str]:
    root = pathlib.Path(root)
    cli = (root / "checkdoc" / "cli.py").read_text(encoding="utf-8")
    flags = known_flags(cli) | {"--help"}   # argparse 自带的，不用 add_argument
    problems: list[str] = []

    for name in DOCS:
        doc = root / name
        if not doc.exists():
            continue
        text = doc.read_text(encoding="utf-8", errors="replace")
        for m in FLAG.findall(text):
            if m not in flags:
                problems.append(f"{name}: 提到 `{m}`，但 cli 里没有这个参数")
        for m in LINK.findall(text):
            if m.startswith(("http", "#", "mailto")):
                continue
            if not (doc.parent / m).resolve().exists():
                problems.append(f"{name}: 链接 {m} 不存在")

    init = (root / "checkdoc" / "__init__.py").read_text(encoding="utf-8")
    if "__version__" not in init:
        problems.append("checkdoc/__init__.py: 没有 __version__（pyproject 的 dynamic 会失败）")
    return problems


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    problems = check(root)
    if not problems:
        print("文档与代码一致：0 处问题")
        return 0
    print(f"发现 {len(problems)} 处：")
    for x in problems:
        print("  -", x)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
