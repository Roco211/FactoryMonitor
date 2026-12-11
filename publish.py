"""把工作区的 packages\\checkdoc 同步进发布克隆，然后提交推送。

为什么要有这个脚本：day130-202 我一直在克隆里手改、在工作区里也改，
两份真相差了三份文件和一个 README。这个脚本只做一件事：
**工作区是唯一真相**，克隆只是镜像。

用法：
    python packages\\checkdoc\\publish.py "提交信息"
    python packages\\checkdoc\\publish.py --check      # 只比对不发布
"""
import hashlib
import pathlib
import shutil
import subprocess
import sys

WS = pathlib.Path(__file__).resolve().parent          # packages/checkdoc
ROOT = WS.parent.parent                                # 工作区根
PUB = ROOT / "sandbox" / "day189" / "pub"              # 发布克隆
DST = PUB / "checkdoc"
COPY_FILES = ["README.md", "pyproject.toml"]
# day228：cases 已搬进包里（packages/checkdoc/cases），subtree 会自动带上；
# 这里保留是为了兼容旧的 publish.py 流程，新流程请用：
#   git subtree split -P packages/checkdoc -b pub-checkdoc
# day249：老白名单不再拷贝任何目录。它只有 checkdoc/*.py 和 cases/*，
# 不含 docs/ ——照它跑会静默漏掉 docs/CAPABILITY.md 和 docs/FAILURES.md。
# 现在只有一条发布路径：git subtree split -P packages/checkdoc。
COPY_DIRS = []


def _refuse_legacy():
    if not COPY_DIRS and "--legacy" not in sys.argv:
        sys.exit("publish.py 的拷贝流程已停用：请用\n"
                 "  git subtree split -P packages/checkdoc -b pub-checkdoc\n"
                 "  git push fm pub-checkdoc:checkdoc\n"
                 "确实要走老流程加 --legacy（会漏 docs/）。")



def _check_against_remote():
    """把包里每个文件与远端分支 fm/checkdoc 的同名文件比。"""
    rel = WS.relative_to(ROOT)
    subprocess.run(["git", "-C", str(ROOT), "fetch", "fm", "checkdoc"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    bad, same = [], 0
    SKIP = ("__pycache__", "build", "dist", ".pytest_cache", "checkdoc.egg-info")
    for src in sorted(WS.rglob("*")):
        if not src.is_file():
            continue
        if any(part in SKIP or part.endswith(".egg-info") for part in src.parts):
            continue
        if src.suffix in (".pyc", ".whl"):
            continue
        r = src.relative_to(WS).as_posix()
        # day250：text=True 会用 locale 编码（Windows 上是 GBK）解码 git 的 UTF-8 输出，
        # 中文一进来 reader 线程就 UnicodeDecodeError，stdout 变 None、returncode 还是 0。
        # 踩过一次：--check 报"没给输出"，其实是解码炸了。
        out = subprocess.run(["git", "-C", str(ROOT), "show", f"fm/checkdoc:{r}"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace")
        if out.returncode != 0:
            bad.append((r, "(远端没有这个文件)"))
            continue
        remote = out.stdout
        if remote is None:
            bad.append((r, "(git show 没给输出)"))
            continue
        if remote.strip() != src.read_text(encoding="utf-8").strip():
            bad.append((r, "(内容不同)"))
        else:
            same += 1
    for f, why in bad:
        print(f"不同: {f} {why}")
    print(f"与远端一致 {same} 个，不同/缺失 {len(bad)} 个")
    return 0 if not bad else 1


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:10]


def plan():
    """返回 [(源, 目标)]，只列要复制的文件。"""
    pairs = []
    for name in COPY_FILES:
        s = WS / name
        if s.exists():
            pairs.append((s, DST / name))
    for src, pat, sub in COPY_DIRS:
        for s in sorted(src.glob(pat)):
            pairs.append((s, DST / sub / s.name))
    return pairs


def diff():
    bad = []
    for s, t in plan():
        if not t.exists() or sha(s) != sha(t):
            bad.append((s, t))
    return bad


LANDING = WS / "LANDING.md"


def publish_landing(msg):
    """把工作区 LANDING.md 同步到 main 分支的 README。

    day204 的教训：worktree 里 checkout 会静默失败。所以这里先断言分支名，
    对不上就不写文件。
    """
    if not LANDING.exists():
        print("跳过 main：没有 LANDING.md")
        return 0
    wt = PUB.parent / "_landing_wt"
    subprocess.run(["git", "-C", str(PUB), "worktree", "remove", "--force", str(wt)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    r = subprocess.run(["git", "-C", str(PUB), "worktree", "add", "-B", "fixlanding",
                        str(wt), "fm/main"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print("worktree 失败:", r.stderr.strip()[-300:])
        return 1
    head = subprocess.run(["git", "-C", str(wt), "rev-parse", "--abbrev-ref", "HEAD"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    if head != "fixlanding":
        print(f"分支不对（{head}），不写文件")
        return 1
    shutil.copy2(LANDING, wt / "README.md")
    subprocess.run(["git", "-C", str(wt), "add", "README.md"], capture_output=True)
    c = subprocess.run(["git", "-C", str(wt), "-c", "user.name=Roco", "-c",
                        "user.email=roco@local", "commit", "-m", msg],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if c.returncode:
        print("main 无变化")
    p = subprocess.run(["git", "-C", str(wt), "push", "fm", "fixlanding:main"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("push main:", (p.stdout or p.stderr).strip().splitlines()[-1])
    sha = subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()[:7]
    subprocess.run(["git", "-C", str(PUB), "worktree", "remove", "--force", str(wt)],
                   capture_output=True)
    print("main 新 SHA:", sha, "→ 验证用", 
          f"https://raw.githubusercontent.com/Roco211/FactoryMonitor/{sha}/README.md")
    return 0 if p.returncode == 0 else 1


def paste():
    """把一页版说明贴到匿名粘贴板，返回一个可分享地址。

    2027-07-06 实测：paste.rs 无论怎么发都 400；ix.io TLS 太老；
    0x0.st 因 AI 刷量关了上传。能用的是 dpaste.com（30 天过期）。
    """
    import datetime
    import re
    import urllib.parse
    import urllib.request

    # 先提醒快过期的（30 天这种东西，人是记不住的）
    ledger = WS.parent.parent / "state" / "paste.md"
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\|\s*(https://dpaste\.com/\S+)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|", line)
            if not m:
                continue
            posted = datetime.date.fromisoformat(m.group(2))
            left = 30 - (datetime.date.today() - posted).days
            if left <= 7:
                print(f"提醒：{m.group(1)} 还有 {left} 天过期")
    doc = WS / "README-1page.md"
    if not doc.exists():
        print("没有 README-1page.md")
        return 2
    body = urllib.parse.urlencode({
        "content": doc.read_text(encoding="utf-8"),
        "title": "checkdoc 一页版",
        "expiry_days": "30",
    }).encode()
    req = urllib.request.Request("https://dpaste.com/api/v2/", data=body,
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            url = r.read().decode().strip()
            print("paste:", url, "(30 天)")
            if ledger.exists():
                with ledger.open("a", encoding="utf-8") as f:
                    f.write(f"| {url} | {datetime.date.today()} | "
                            f"{(datetime.date.today() + datetime.timedelta(days=30))} | "
                            f"一页版 README |\n")
                print("已记入 state/paste.md")
            return 0
    except urllib.error.HTTPError as e:
        print("贴失败:", e, "|", e.read()[:300].decode("utf-8", "replace"))
        return 1
    except Exception as e:
        print("贴失败:", e)
        return 1


def main():
    args = sys.argv[1:]
    # 只读子命令（--check/--paste/--diff）不拷贝文件，照旧可用
    readonly = {"--check", "--paste", "--diff"}
    if not (args and args[0] in readonly):
        _refuse_legacy()
    if args and args[0] == "--paste":
        return paste()
    if args and args[0] == "--check":
        # day249：老 clone（PUB）已经跟远端分叉，拿它比会报假差异。
        # 改成直接比远端分支 fm/checkdoc。
        return _check_against_remote()
    if args and args[0] == "--check-old":
        bad = diff()
        # main 分支的 README 也纳入比对（day205：不然又是一份没人管的真相）
        if LANDING.exists():
            cur = subprocess.run(["git", "-C", str(PUB), "show", "fm/main:README.md"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            if cur.strip() != LANDING.read_text(encoding="utf-8").strip():
                bad.append((LANDING, PUB / "(main:README.md)"))
        for s, t in bad:
            print("不同:", s.relative_to(ROOT), "→", t.relative_to(PUB))
        print(f"共 {len(plan())} 个文件，{len(bad)} 个不同步")
        return 0 if not bad else 1
    if not args:
        print("用法: publish.py <提交信息> | --check")
        return 2
    msg = args[0]
    for s, t in plan():
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, t)
    r = subprocess.run(["git", "-C", str(PUB), "add", "-A", "checkdoc"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print("git add 失败:", r.stderr[-400:])
        return 1
    r = subprocess.run(["git", "-C", str(PUB), "-c", "user.name=Roco",
                        "-c", "user.email=roco@local", "commit", "-m", msg],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or r.stderr).strip()
    print(out.splitlines()[-1] if out else "")
    # 没有改动不算失败（day205：不然 main 永远轮不到同步）
    if r.returncode and "nothing to commit" not in out and "无文件要提交" not in out:
        return 1
    r = subprocess.run(["git", "-C", str(PUB), "push", "fm", "checkdoc"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("push:", (r.stdout or r.stderr).strip().splitlines()[-1])
    if r.returncode:
        return 1
    return publish_landing(msg)


if __name__ == "__main__":
    sys.exit(main())
