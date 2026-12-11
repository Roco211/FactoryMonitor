"""纯代码能做的检查。LLM 那层在 day156 之后再说。"""
import os
import re
import pathlib

ROOT = pathlib.Path(os.environ.get("MEMAUDIT_ROOT") or pathlib.Path(__file__).resolve().parents[3])
# day269：原来写死 parents[3]，别人 clone 下来就跑在自己机器上找不到 journal/。
#         MEMAUDIT_ROOT 是给验收脚本用的（也是"别人能跑"的前提）。

DAY = re.compile(r"^day\s*[:：]\s*(\d+)", re.M)
DATE = re.compile(r"^date\s*[:：]\s*(\S+)", re.M)
BAL = re.compile(r"余额：\s*`?\$([\d.]+)`?")
JDAY = re.compile(r"^#\s*(\d{4}-\d{2}-\d{2})\s*day(\d+)", re.M)
ARTIFACT = re.compile(r"^-\s*`([^`]+)`", re.M)
SPEND_J = re.compile(r"今日：\s*\$([\d.]+)")              # 先去掉 ** 再匹配（兼容 **今日：$0**）
SPEND_M = re.compile(r"今日：\s*\$([\d.]+)")             # money.md 同（先去掉 **）


def read(p):
    # day183：读不到就返回空串。原来直接抛 FileNotFoundError，
    #         于是同一个缺文件在 money_last / 花费解析 / 汇总三处各崩一次，
    #         我打了三次补丁才明白：**一处读，别三处读**。
    fp = pathlib.Path(p)
    return fp.read_text(encoding="utf-8") if fp.exists() else ""


def state_facts():
    s = read(ROOT / "state/STATE.md")
    return {"day": int(DAY.search(s).group(1)), "date": DATE.search(s).group(1)}


def money_last():
    # day183：夹具目录里没有 money.md 时这里直接 FileNotFoundError，
    #         整个 run() 崩在一句余额上。缺文件应该"跳过"，不是"炸掉"。
    if not (ROOT / "state/money.md").exists():
        return None
    s = read(ROOT / "state/money.md")
    m = BAL.findall(s)
    return m[-1] if m else None


def _section(s, title):
    r"""取 `## 今天的产物` 那一节（到下一个 ## 或文件尾）。"""
    m = re.search(rf"^##+\s*{title}.*?$([\s\S]*?)(?=^##+\s|\Z)", s, re.M)
    return m.group(1) if m else ""


def journal_facts(jp):
    s = read(jp)
    h = JDAY.search(s)
    # day156：原来对整篇扫 `- \`路径\``，把我正文里**引用**的假路径也当成了产物
    #         （今天这篇 journal 里就贴着 `sandbox\day155\not_real.py`）。
    arts = ARTIFACT.findall(_section(s, "今天的产物") or "")
    return {"date": h.group(1) if h else None,
            "day": int(h.group(2)) if h else None,
            "balance": (BAL.search(s) or [None]) and (BAL.search(s).group(1) if BAL.search(s) else None),
            "artifacts": arts}


def run(day=None):
    """day：日期字符串（"2027-09-02"）或 None=最新一篇。

    day266：这个参数一直是装饰——签名收着它，函数体只取 `js[-1]`。
    于是 `run("2027-09-02")` 也回最新的那篇，看起来像审计了指定日期。
    """
    st = state_facts()
    js = sorted(x for x in (ROOT / "journal").glob("*.md") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.stem))
    if day:
        want = ROOT / "journal" / f"{day}.md"
        if not want.exists():
            raise FileNotFoundError(f"没有 journal/{day}.md（现有 {len(js)} 篇）")
        jp = want
    else:
        jp = js[-1]
    jf = journal_facts(jp)
    issues, ok = [], []

    # day176：原来写 "应差 1"，一天推两天（压缩日）时会误报。
    #         现在只报两种：journal 比 STATE 新（倒挂）、或者差 > 1（漏写整天）。
    if jf["day"] is not None:
        gap = st["day"] - jf["day"]
        if gap < 1:
            issues.append(f"journal 写 day{jf['day']}，STATE day={st['day']}（journal 比 STATE 新）")
        elif gap > 1:
            issues.append(f"journal day{jf['day']} 与 STATE day={st['day']} 差 {gap} 天（可能漏写整天）")
        else:
            ok.append("day 号")

    bal = money_last()
    if jf["balance"] and bal and jf["balance"] != bal:
        issues.append(f"journal 余额 ${jf['balance']} ≠ money.md 最后 ${bal}")
    elif jf["balance"] and bal:
        ok.append("余额")

    missing = []
    for a in jf["artifacts"]:
        p = pathlib.Path(a)
        if not p.is_absolute():
            p = ROOT / a
        # 只查带扩展名的路径，句子片段不当文件
        if p.suffix and not p.exists():
            missing.append(a)
    if missing:
        issues.append("产物里列了不存在的文件：" + ", ".join(missing))
    elif jf["artifacts"]:
        ok.append(f"产物 {len(jf['artifacts'])} 条")

    # day156：花费对账。mtime 那条路走不通——机器时钟是 2026-12，故事日历是 2027-05，
    #         "文件是不是今天动的"在这个环境里永远对不上，所以只能比"自己写下来的数"。
    js_text = read(jp)
    # day183：同一个缺文件在两处崩（money_last 后面还有这里）。
    #         这次一并守：没 money.md 就跳过"今日花费"这一项。
    money_txt = read(ROOT / "state/money.md").replace("**", "") if (ROOT / "state/money.md").exists() else ""
    mt = SPEND_M.search(money_txt)
    jt = SPEND_J.search(js_text.replace("**", ""))
    all_m = SPEND_M.findall(money_txt)
    if jt and all_m:
        if jt.group(1) != all_m[-1]:
            issues.append(f"journal 今日花费 ${jt.group(1)} ≠ money.md 最后一天 ${all_m[-1]}")
        else:
            ok.append("今日花费")
    elif all_m and not jt:
        ok.append("今日花费（journal 没写，跳过）")

    # day186：案例集自查。约定是"每篇必须贴原样输出"，那就要有人管这件事，
    #         否则约定只活在 README 里。
    cdir = ROOT / "cases"
    if cdir.is_dir():
        if not (cdir / "README.md").exists():
            issues.append("cases/ 有目录但缺 README.md（索引）")
        bad = []
        n = 0
        for f in sorted(cdir.glob("*.md")):
            if f.name == "README.md":
                continue
            n += 1
            t = read(f)
            if "## 真实输出" not in t or "```" not in t:
                bad.append(f.name)
        if bad:
            issues.append("案例缺「## 真实输出」或代码块：" + ", ".join(bad))
        if n and not bad:
            ok.append(f"案例 {n} 篇")

    return {"journal": jp.name, "issues": issues, "ok": ok}
