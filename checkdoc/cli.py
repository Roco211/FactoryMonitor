"""checkdoc：对一份文档做数值验算。

幕二（day61–120）的唯一交付物。两段：
  1. extract.extract(text) -> [式子字符串]     （模型：只抄不算）
  2. verify.verify(eqs)     -> [{key,stated,computed,ok}]  （模型：算 + 判）

day61 第一版把这两段当成一段写了，import 时才发现 verify.py 里没有 verify_chunk。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time

_HERE = pathlib.Path(__file__).resolve()
_REPO = _HERE.parents[3]

from checkdoc import llm  # noqa: E402
from checkdoc.verify import verify, audit  # noqa: E402
from checkdoc.extract import extract  # noqa: E402

# day62：GBK 控制台下 print 非 GBK 字符会直接 UnicodeEncodeError（今天就崩过一次）
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

_BAD_PUNCT = set("،؛؟٬٫")  # 阿拉伯逗号等，模型偶尔会吐出来



# day131：day129 在真材料上撞了 502，打出来的是一整段 JSON 加一句 "an empty reply"。
#         那不是给人看的。这里把最常见的两种翻译成人话，其余照旧原样抛。
_LLM_HINTS = (
    ("empty reply",
     "模型返回了空内容——多半是输出预算全花在思考上（材料越长越容易）。"
     "先把 --max-chars 调小（比如 600）再试。"),
    ("502",
     "网关 502，不是参数写错。重试一次通常就好；连续两次就换短一点的材料。"),
    # day150：day149 新加的 RuntimeError 里没有 "empty reply"/"502" 这两个词，
    #         所以它掉到 _die_llm 却一句提示都没有——报错清楚，人还是不知道该干什么。
    ("都空",
     "三轮都空：输出预算一直不够。把 --max-chars 调小（比如 600），或者把材料切两段分别跑。"),
)


def _llm_hint(exc):
    s = str(exc)
    for key, hint in _LLM_HINTS:
        if key in s:
            return hint
    return None


def _die_llm(exc):
    """打印原始错误 + 人话提示，返回退出码 6。"""
    print(f"调用模型失败：{exc}", file=sys.stderr)
    h = _llm_hint(exc)
    if h:
        print(h, file=sys.stderr)
    else:
        # day151：表里没有对应键的错误（今天实测 `socket timeout after 400s`）原来只有原文、
        #         一句提示都没有。宁可给一句"不知道，但你可以先这么试"，也别让人对着原文干瞪眼。
        print("这一条我没见过对应的提示（错误原文在上面）。"
              "先做两件事：把 --max-chars 调小一半重试一次；还是不行就换个时间再跑，"
              "并把上面那行原文抄进 issue。", file=sys.stderr)
    return 6


def _decode(path: pathlib.Path) -> str:
    """day184：day83 的编码修复只覆盖了非 html 分支。
    GBK 的 .html 仍然走 `read_text(encoding="utf-8", errors="replace")`——
    33 字节读成 22 个乱码字，然后报"抽不出式子（不是故障）"。
    现在两支共用这一处：utf-8 → gbk → gb18030。"""
    raw = path.read_bytes()
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    print(f"这个文件既不是 utf-8 也不是 gbk: {path}", file=sys.stderr)
    raise SystemExit(2)


def _read(path: pathlib.Path) -> str:
    if path.suffix.lower() not in {".html", ".htm"}:
        return _decode(path)
    if path.suffix.lower() in {".html", ".htm"}:
        raw = _decode(path)
        raw = re.sub(r"(?s)<script.*?</script>", " ", raw)
        raw = re.sub(r"(?s)<style.*?</style>", " ", raw)
        raw = re.sub(r"<[^>]+>", " ", raw)
        return re.sub(r"\s+", " ", raw.replace("&nbsp;", " ")).strip()
    return _decode(path)


def _write_json(path: pathlib.Path, row: dict) -> None:
    """day72：目录不存在就崩在最后一步，而且崩之前已经把 API 钱花了。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"写到 {path}", file=sys.stderr)


def _auto_warn(decisions) -> str | None:
    """day273：自决层说要 `split`，但 split 没实现——不能装作没说过。"""
    if decisions and decisions[-1].get("action") == "split":
        return "wanted_split"
    return None


def _guess_year(text: str):
    """从材料里猜一个年份：出现最多的 `20xx年`。猜不到返回 None。

    day273：`retry_year` 需要年份，但人不会每次都传 --year。猜比不猜好，
    但猜错会把"不同时点"当成"同一时点"——所以只在决定要求重抽时才用。
    """
    import collections
    import re
    hits = re.findall(r"(20\d{2})\s*年", text)
    return collections.Counter(hits).most_common(1)[0][0] if hits else None


def _conflicts(args) -> int:
    """day70：两份材料对同一批「量」的两次陈述，值不一样就报。"""
    from checkdoc.conflicts import Degraded, compare, ensure_ok, extract_checked

    if not args.other:
        print("--kind conflicts 要两个文件：checkdoc --kind conflicts A.txt B.txt", file=sys.stderr)
        return 3
    if not args.other.exists():
        print(f"找不到文件: {args.other}", file=sys.stderr)
        return 2

    _t0 = time.perf_counter()
    _row0 = llm.ledger_total()["rows"]
    # day128：跟 numbers 那条路对齐——截断必须说出来（day127 在真材料上吃过这个亏）。
    _fa, _fb = _read(args.file), _read(args.other)
    a_text = _fa[: args.max_chars * 4]
    b_text = _fb[: args.max_chars * 4]
    if len(a_text) < len(_fa) or len(b_text) < len(_fb):
        print(f"读入 A {len(a_text)}/{len(_fa)} 字 / B {len(b_text)}/{len(_fb)} 字"
              f"（超出部分未处理，--max-chars 可调）", file=sys.stderr)
    else:
        print(f"读入 A {len(a_text)} 字 / B {len(b_text)} 字", file=sys.stderr)

    dy = None if args.no_year else args.year

    def _pass(year):
        ai, am = extract_checked(a_text, args.file.stem[:20], default_year=year)
        bi, bm = extract_checked(b_text, args.other.stem[:20], default_year=year)
        mm = compare(ai, bi, tag=args.file.stem[:20], tol_rel=args.tol_rel / 100.0)
        return ai, am, bi, bm, mm

    decisions = []
    gave_up = None
    try:
        a_items, a_meta, b_items, b_meta, m = _pass(dy)
    except RuntimeError as e:
        return _die_llm(e)
    print(f"抽到 A {a_meta['n']} 条 / B {b_meta['n']} 条 "
          f"(tries {a_meta['tries']}/{b_meta['tries']})", file=sys.stderr)

    # day273：`--auto` 接上自决层。这里只做两件它要求的事（重抽年份 / 放弃），
    #         `split` 还没实现，遇到就退回"出报告"并记一笔。
    split_used = None
    if args.auto:
        from checkdoc.decide import decide
        from checkdoc.splitter import split_by_paragraph

        # day275：切得开吗——决定给不给 split 的前提
        split_ok = (
            len(split_by_paragraph(a_text, target_chars=400)) > 1
            or len(split_by_paragraph(b_text, target_chars=400)) > 1
        )

        d = decide(a_meta, b_meta, m, have_year=bool(dy), splittable=split_ok)
        decisions.append({"pass": 1, **d})
        print(f"[auto] 第 1 次：{d['action']} — {d['why']}", file=sys.stderr)
        if d["action"] == "retry_year" and dy is None:
            guess = _guess_year(a_text + "\n" + b_text)
            if guess:
                print(f"[auto] 用 {guess} 再抽一次", file=sys.stderr)
                try:
                    a_items, a_meta, b_items, b_meta, m = _pass(guess)
                except RuntimeError as e:
                    return _die_llm(e)
                d2 = decide(a_meta, b_meta, m, have_year=True, splittable=split_ok)
                decisions.append({"pass": 2, "year_used": guess, **d2})
                print(f"[auto] 第 2 次：{d2['action']} — {d2['why']}", file=sys.stderr)
                if d2["action"] == "give_up":
                    gave_up = d2["why"]
            else:
                gave_up = "材料里猜不到年份"
        elif d["action"] == "split" and split_ok:
            # day285：`split` 从"想要"变成"能做"。只改"一次喂多少"，不改判据。
            from checkdoc.splitrun import split_extract

            print("[auto] 分段重抽：两侧各按段抽一遍", file=sys.stderr)

            def _ex(t, tag, year=None):
                return extract_checked(t, tag, year)

            try:
                ai, sa = split_extract(a_text, "A", target=400, default_year=dy, extractor=_ex)
                bi, sb = split_extract(b_text, "B", target=400, default_year=dy, extractor=_ex)
            except RuntimeError as e:
                return _die_llm(e)
            a_meta = {"n": len(ai), "tries": [len(ai)], "degraded": sa["degraded"],
                      "blocks": sa["blocks"], "per_block": sa["per_block"]}
            b_meta = {"n": len(bi), "tries": [len(bi)], "degraded": sb["degraded"],
                      "blocks": sb["blocks"], "per_block": sb["per_block"]}
            m = compare(ai, bi, tag=args.file.stem[:20], tol_rel=args.tol_rel / 100.0)
            split_used = {"a_blocks": sa["blocks"], "b_blocks": sb["blocks"],
                          "a_per_block": sa["per_block"], "b_per_block": sb["per_block"]}
            d2 = decide(a_meta, b_meta, m, have_year=bool(dy), splittable=False)
            decisions.append({"pass": 2, "split": True, **d2})
            print(f"[auto] 分段后：{d2['action']} — {d2['why']}", file=sys.stderr)
            if d2["action"] == "give_up":
                gave_up = d2["why"]
        elif d["action"] == "give_up":
            gave_up = d["why"]

    try:
        ensure_ok(a_meta, b_meta)
    except Degraded as e:
        print(f"拒绝出报告：{e}", file=sys.stderr)
        return 5
    # day101：0 对和"全部一致"在报告里长得一样。明确说一句"没有可比的量"。
    # day111：`compare()` 那边也有 warn（day110 接的），这里原来无条件覆盖成 None——
    #         等于 day110 那套判断在 CLI 路径上从来没生效过。现在以 compare 为准，CLI 只兜底。
    _warn = m.get("warn")
    # day113：alias 提示原来只在 warn 为 None 时才打，warn 一有内容就被吞（day111 的挂账）。
    #         现在无条件打——它是"我丢了几对"的独立信号，不该跟 warn 抢出口。
    if m.get("alias"):
        print(f"另有 {len(m['alias'])} 对名字只差前缀、值相同（见 alias，未计入 mismatch）",
              file=sys.stderr)
    if _warn is None and len(m["pairs"]) == 0 and m["n_a"] and m["n_b"]:
        # day103：alias 非空时，"没有可比的量"和"这两个是一个量"会自相矛盾。
        if m.get("alias"):
            _warn = "only_alias_matches"
            print(f"没有严格配对的量，但 {len(m['alias'])} 对名字只差前缀、值相同（见 alias）",
                  file=sys.stderr)
        else:
            _warn = "no_comparable_quantity"
            print("两份材料里没有可比的量（pairs=0）——这不是\"一致\"，是没对上", file=sys.stderr)
    # day114：诊断落当次（day113 想查 syn 那 79 秒，旧结果里没有 meta）
    _rows = llm.ledger_since(_row0)
    diag = {
        "secs": round(time.perf_counter() - _t0, 1),
        "calls": len(_rows),
        "out_tokens": sum(int(r.get("out_tokens") or 0) for r in _rows),
        # day144：每个 run 多少钱一直靠"调用数×中位数"推，账本就在手边却不读
        "cost": round(sum(float(r.get("actually") or 0) for r in _rows), 6),
        "failed_calls": sum(1 for r in _rows if r.get("failed")),
        "tries": [a_meta["tries"], b_meta["tries"]],
        "degraded": [a_meta["degraded"], b_meta["degraded"]],
    }
    if decisions and decisions[-1].get("action") == "split":
        print("[auto] 它想分段重抽（split），但这一版没实现——报告可能不全", file=sys.stderr)

    print(f"[diag] {diag['secs']}s 调用 {diag['calls']} 次 出 {diag['out_tokens']} token", file=sys.stderr)

    # day280：`give_up` 原来直接 return 5，连 JSON 都不写——用户只拿到"我放弃了"。
    #         现在照常出报告，标明 partial，退出码仍是 5。
    row = {"a": str(args.file), "b": str(args.other),
           "partial": bool(gave_up), "gave_up": gave_up,
           "n_a": m["n_a"], "n_b": m["n_b"], "diag": diag,
           "pairs": m["pairs"], "mismatch": m["mismatch"],
           "unverified": m["unverified"], "other_time": m["other_time"],
           "only_a": m["only_a"], "only_b": m["only_b"],
           # day100：`loose`（前缀差异配对）compare 里一直算，报告里从来没带走。
           "loose": m.get("loose", []),
           "alias": m.get("alias", []),
           "warn": _warn or _auto_warn(decisions),
           "decisions": decisions,
           # day72：报告不带 items，出现"没配上"时查不出来源
           "items_a": m["items_a"], "items_b": m["items_b"],
           # day281：`decide` 的输入契约是 (meta_a, meta_b, result)，但 `row` 里从来
           #         没存这两个 meta——拿落盘 JSON 回放，`decide` 只看到 None，
           #         于是一律回"一侧抽不出（None/None）"。存进去，回放才有意义。
           "meta_a": a_meta, "meta_b": b_meta,
           # day285：报告要说清"这份结果是分段抽出来的"
           "split_used": split_used}
    print(json.dumps(row, ensure_ascii=False, indent=2))
    if args.json:
        _write_json(args.json, row)
    if gave_up:
        print(f"[auto] 放弃（结果标 partial）：{gave_up}", file=sys.stderr)
        return 5
    return 0


_CASES_HINT = (
    "样例数据不在 wheel 里（只发代码）。仓库里有一份：\n"
    "  https://github.com/Roco211/FactoryMonitor/tree/checkdoc/cases\n"
    "clone 下来再 `checkdoc --replay cases/example-run.json`；或给它一个 --json 文件。"
)

def _run_replay(path: pathlib.Path, out: pathlib.Path | None) -> int:
    """day219：别人 clone 下来、没有 key，也能复现我报告里的那些数字。"""
    if not path.exists():
        print(f"找不到文件: {path}", file=sys.stderr)
        if "case" in str(path).replace("\\", "/") or path.suffix == ".json":
            print(_CASES_HINT, file=sys.stderr)
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:                      # noqa: BLE001
        print(f"不是合法 JSON: {path} ({type(e).__name__}: {e})", file=sys.stderr)
        return 2
    from .conflicts import compare          # cli 里 compare 一直是局部 import

    if not isinstance(data, dict):
        print(f"这份 JSON 顶层不是对象（是 {type(data).__name__}），没法重放: {path}", file=sys.stderr)
        return 2

    a = data.get("items_a") or []
    b = data.get("items_b") or []
    if not a and not b:
        print(f"这份 JSON 里没有 items_a/items_b，没法重放: {path}", file=sys.stderr)
        return 2
    m = compare(a, b)
    stored = data.get("mismatch")
    print(f"重放 {path}")
    print(f"  n_a={len(a)} n_b={len(b)} pairs={len(m['pairs'])} mismatch={len(m['mismatch'])} "
          f"loose={len(m['loose'])} alias={len(m['alias'])} "
          f"other_time={len(m['other_time'])} unverified={len(m['unverified'])}")
    if isinstance(stored, list):
        ok = len(stored) == len(m["mismatch"])
        print(f"  落盘时 mismatch={len(stored)} → {'一致' if ok else '不一致'}")
    for x in m["mismatch"]:
        print(f"  ! {x['key']} {x['a']} vs {x['b']}")
    if out:
        _write_json(out, {"replay": str(path), "n_a": len(a), "n_b": len(b), **m})
        print(f"  已写 {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """把参数定义单独拎出来：docscheck 要读默认值，不能靠 repeating。"""
    ap = argparse.ArgumentParser(prog="checkdoc", description="对一份文档做数值验算")
    # day76：README 里写了 --version，先加再验证——不能写了不算
    ap.add_argument("--version", action="version",
                    version=f"checkdoc {__import__('checkdoc').__version__}")
    ap.add_argument("file", type=pathlib.Path, nargs="?")
    ap.add_argument("other", type=pathlib.Path, nargs="?",
                    help="--kind conflicts 时的第二份材料")
    ap.add_argument("--auto", action="store_true",
                    help="让程序自己决定要不要重来一次（retry_year/give_up）；失败重抽会多花一次钱")
    ap.add_argument("--kind", choices=["numbers", "conflicts"], default="numbers",
                    help="numbers：验一份文档里的算式；conflicts：两份材料对同一批量的陈述")
    ap.add_argument("--max-chars", type=int, default=1500,
                    help="单次送给模型的材料上限（字）；默认 1500，读文件时按 4 倍字符截断。散文/长表格容易 502，建议 800 以内")
    ap.add_argument("--json", type=pathlib.Path, help="把完整结果写成 JSON（含 diag）")
    ap.add_argument("--no-year", action="store_true",
                    help="不把 --year 当默认年份：条目没写年就记 ?（day94）")
    ap.add_argument("--tol-rel", type=float, default=0.0, metavar="PCT",
                    # 注意：argparse 会对 help 做 % 格式化，字面百分号必须写成 %%
                    help="相对容差，百分数：0.2 表示 0.2%%（内部除以 100）；"
                         "9.01 与 9.02 差 0.111%%，所以 --tol-rel 0.2 会把它们判成一致")
    ap.add_argument("--cross-sentence", action="store_true",
                    help="抽取时把前文的基数补进式子（day119 实测：q3 由 1 条到 2 条，"
                         "并抓到了那处 9 倍错；没有基数时不编）")
    ap.add_argument("--year", type=int,
                    help="材料整体属于哪一年；条目自己没写年份时用它（day88 接通）")
    ap.add_argument("--replay", type=pathlib.Path,  # 缺文件会打印仓库地址（样例不在 wheel 里）
                    help="离线重放：读一份 --json 输出（含 items_a/items_b），重算比对，不调模型（day219）")
    ap.add_argument("--selfcheck", action="store_true",
                    help="离线自检：只跑纯函数（比对/归一/单位），不调模型、不要 key（day215）")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    # day117：`_t0`/`_row0` 原来只定义在 `_run_conflicts` 里，numbers 这条路用它们会 NameError。
    #         放到 main 开头，两个分支各自有一份局部副本也不冲突。
    _t0 = time.perf_counter()
    _row0 = llm.ledger_total()["rows"]

    # day215：装完不联网也要能证明"代码没坏"
    if args.selfcheck:
        from .selfcheck import run
        return run()

    if args.replay:
        return _run_replay(args.replay, args.json)

    if args.file is None:
        ap.print_usage(sys.stderr)
        print("缺文件：要么给一个文件，要么用 --selfcheck", file=sys.stderr)
        return 2

    # day83：传目录 / 无权限 / 不可读时，原来会甩 PermissionError 的 traceback。
    if not args.file.exists():
        print(f"找不到文件: {args.file}", file=sys.stderr)
        return 2
    if args.file.is_dir():
        print(f"这是一个目录不是文件: {args.file}", file=sys.stderr)
        return 2
    try:
        probe = args.file.open("rb").read(64)
    except OSError as e:
        print(f"读不了这个文件: {args.file} ({e})", file=sys.stderr)
        return 2
    del probe
    if args.kind == "conflicts":
        return _conflicts(args)

    # day127：第一次在真材料上被"静默截断"咬到——2500 字只读 1500，人不知道后面被丢了。
    full = _read(args.file)
    text = full[: args.max_chars]
    if len(text) < len(full):
        print(f"读入 {len(text)} 字 / 原文 {len(full)} 字"
              f"（后 {len(full) - len(text)} 字未处理，--max-chars 可调）", file=sys.stderr)
    else:
        print(f"读入 {len(text)} 字", file=sys.stderr)
    # day83：GBK 文件读成乱码时，原来只会说"抽不出式子"——分不清是没式子还是没读对。
    if not any(ch.isdigit() for ch in text):
        print(f"这段文本里一个数字都没有（{args.file} {len(text)} 字）"
              f"——多半是编码不对，或者本来就不是数据文", file=sys.stderr)
        return 5

    try:
        eqs = extract(text, tag=args.file.stem[:20], v2=args.cross_sentence)
    except RuntimeError as e:
        return _die_llm(e)
    print(f"抽出 {len(eqs)} 条式子", file=sys.stderr)
    if not eqs:
        # day152：以前一律说"抽不出式子"，读的人会以为工具坏了。可两种材料都长这样：
        #         (a) 里面根本没有可验算的等式（一个值 + 一个增速，基数不在材料里）；
        #         (b) 工具真没读进去。
        #         材料里有数字时，(a) 远比 (b) 常见——把这句话说清楚。
        print("抽不出式子（这份材料里没有能验算的等式）", file=sys.stderr)
        if any(ch.isdigit() for ch in text):
            print("它有数字，但没有「两个以上数值之间的关系」（比如只有一个值和一个增速、"
                  "基数不在材料里）——这是正常结果，不是故障。", file=sys.stderr)
        return 4

    rows = verify(eqs)
    fixed, suspect, unparsed = audit(rows)
    # day81: `not r["ok"]` 把 ok=None（抠不出数、判不了）也算成"写错了"。
    #        三态里 unknown 不是 false —— 这是 day25 那条判据又忘了。
    bad = [r["key"] for r in rows if r["ok"] is False]
    # day117：`--json` 的 help 写着"含 diag"，但 diag 只在 conflicts 分支里算过——
    #         numbers 这条路走的是"没有 diag"的旧代码。现在两边都记得下。
    _rows = llm.ledger_since(_row0)
    diag = {
        "secs": round(time.perf_counter() - _t0, 1),
        "calls": len(_rows),
        "out_tokens": sum(int(r.get("out_tokens") or 0) for r in _rows),
        # day144：每个 run 多少钱一直靠"调用数×中位数"推，账本就在手边却不读
        "cost": round(sum(float(r.get("actually") or 0) for r in _rows), 6),
        "failed_calls": sum(1 for r in _rows if r.get("failed")),
        "tries": None,          # numbers 分支没有塌缩重试，day98 那套只用在 conflicts
        "degraded": None,
    }
    print(f"[diag] {diag['secs']}s 调用 {diag['calls']} 次 出 {diag['out_tokens']} token", file=sys.stderr)
    row = {"file": str(args.file), "chars": len(text), "n_eq": len(eqs),
           "n_checked": len(rows), "false": bad, "fixed": fixed,
           "suspect": suspect, "unparsed": unparsed, "checks": rows, "diag": diag}
    print(json.dumps(row, ensure_ascii=False, indent=2))
    if args.json:
        _write_json(args.json, row)      # day74：和 conflicts 分支走同一条落盘路径
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
