"""day254：README 里提到的 --参数 与真实 --help 对账。

只做两件事：
1. README 有、--help 没有 → 幽灵功能
2. --help 有、README 没提 → 没写进文档
"""
import pathlib
import re
import subprocess
import sys

PKG = pathlib.Path(__file__).resolve().parents[1]   # packages/checkdoc
README = PKG / "README.md"


def readme_flags() -> set[str]:
    text = README.read_text(encoding="utf-8")
    return set(re.findall(r"--[a-z][a-z0-9-]+", text))


def help_text() -> str:
    out = subprocess.run(
        [sys.executable, "-m", "checkdoc", "--help"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return out.stdout or ""


def main() -> int:
    flags = readme_flags()
    h = help_text()
    in_help = set(re.findall(r"--[a-z][a-z0-9-]+", h))
    ghost = sorted(f for f in flags if f not in in_help)
    missing = sorted(f for f in in_help if f not in flags)
    print(f"README 提到 {len(flags)} 个参数，--help 有 {len(in_help)} 个")
    print(f"幽灵（README 有、--help 没有）: {ghost}")
    print(f"没写进 README 的: {missing}")
    # git 里那些不是本程序的参数，排除一下（--legacy 等）
    real_ghost = [f for f in ghost if f not in {"--legacy", "--dry-run", "--help"}]
    print(f"需要处理的幽灵: {real_ghost}")
    return 0 if not real_ghost else 1


if __name__ == "__main__":
    sys.exit(main())
