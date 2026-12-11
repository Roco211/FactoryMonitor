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




# ---- 默认值表：从 argparse 生成，再逐字比对 ----
DEFAULTS_DOC = "docs/DEFAULTS.md"


def _parser():
    import importlib
    cli = importlib.import_module("checkdoc.cli")
    return cli.build_parser() if hasattr(cli, "build_parser") else None


def _actions(parser):
    """argparse 的 `_actions` 是私有属性；拿不到就明确说，不要假装检查过了。"""
    return getattr(parser, "_actions", None)


def render_defaults(parser) -> str | None:
    acts = _actions(parser)
    if acts is None:
        return None
    rows = ["# 参数默认值（由 `python -m checkdoc.docscheck --write-defaults` 生成，别手改）", "",
            "| 参数 | 默认 |", "| --- | --- |"]
    for a in acts:
        if not a.option_strings or a.dest == "help" or "version" in a.option_strings:
            continue
        dv = a.default
        dv = "None" if dv is None else (str(dv) if not hasattr(dv, "name") else str(dv))
        rows.append(f"| `{a.option_strings[0]}` | `{dv}` |")
    return "\n".join(rows) + "\n"


def check_defaults(root: pathlib.Path) -> tuple[list[str], str]:
    """返回 (问题列表, 说明)。拿不到 argparse 内部结构时返回说明，不当作通过。"""
    parser = _parser()
    if parser is None:
        return [], "cli 里没有 build_parser()，跳过默认值检查"
    want = render_defaults(parser)
    if want is None:
        return [], "argparse 的内部结构变了（拿不到 _actions），跳过默认值检查"
    f = root / DEFAULTS_DOC
    if not f.exists():
        return [f"{DEFAULTS_DOC}: 不存在（跑 `python -m checkdoc.docscheck --write-defaults` 生成）"], ""
    if f.read_text(encoding="utf-8") != want:
        return [f"{DEFAULTS_DOC}: 与 argparse 不一致（跑 `python -m checkdoc.docscheck --write-defaults` 重新生成）"], ""
    return [], ""


def write_defaults(root: pathlib.Path) -> int:
    parser = _parser()
    if parser is None:
        print("cli 里没有 build_parser()，无法生成")
        return 2
    if render_defaults(parser) is None:
        print("argparse 内部结构变了，无法生成")
        return 2
    f = root / DEFAULTS_DOC
    f.parent.mkdir(exist_ok=True)
    # day283：不传 newline 时 Path.write_text 在 Windows 上写 CRLF，
    #         git 每次都要"下一次触碰转 LF"，仓库里就会出现莫名的换行 diff。
    f.write_text(render_defaults(parser), encoding="utf-8", newline="\n")
    print("已写", f, f.stat().st_size, "字节")
    return 0


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    root = pathlib.Path(__file__).resolve().parent.parent
    if "--write-defaults" in argv:
        return write_defaults(root)
    dprobs, dnote = check_defaults(root)
    problems = check(root) + dprobs
    if dnote:
        print("SKIP ", dnote)
    if not problems:
        print("文档与代码一致：0 处问题")
        return 0
    print(f"发现 {len(problems)} 处：")
    for x in problems:
        print("  -", x)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
