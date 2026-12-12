"""`--kind conflicts`：同一份材料里，两段说同一个量、但值不一样。

和前两段的分工：
  extract  材料 → 能验算的算式（只抄）
  verify   算式 → 算 + 判（只算）
  conflicts 段A + 段B → 同一个量、两个值（不算，只对）

规矩：
- 判断类调用给全文，不给上下文切片（day35）。
- 量名让模型写、我再归一化（day47：它按出处起名过）。
- **day64 的 bug**：`compare()` 曾经收 text 再自己抽，我传 list 它不报错，
  把 repr 重抽一遍 → 白花 $0.0099。今天改成收 items，并且 `assert isinstance`。
- **day64 的漏**：quantity 没有年份维度，2023 的 39218 和 2024 的 41314 被配成矛盾（精确率 1/3）。
  今天 quantity 带上 year；**跨年不叫矛盾，叫"不同时点"**。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys



from . import llm as agent_run  # day77

SCHEMA = {
    "name": "items",
    "schema": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "quantity": {"type": "string"},
                        "year": {"type": ["string", "null"]},
                        "value": {"type": "number"},
                        "quote": {"type": "string"},
                    },
                    "required": ["quantity", "year", "value", "quote"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["items"],
        "additionalProperties": False,
    },
    "strict": True,
}

SYS = (
    "你是审计员。从一段材料里找出所有「某个量 = 某个值」的陈述。"
    "quantity 写这个量叫什么，12 字以内，**不要写它出自哪一段**；"
    # day107：旧措辞是 "只写 4 位数字…材料没说就填 null，不要猜"——实测模型倾向直接 null。
    #         改成"先说为什么能定，再给数字"，并把"段落开头的年份管整段"讲明。
    # day224：材料里出现「Q3」「上半年」「2024Q3」时，旧 prompt 只认 4 位年份 → 时间信息整条丢掉，
    #         compare 只能走"缺年份"分支塞进 unverified（day144 的 2/2 就是这么来的）。
    "year 照抄材料里的时间标记：能确定年份的写 4 位数字（「2024 年末」→ 2024）；"
    "只说了季度/半年的照抄成「Q3」「上半年」「2024Q3」这样的短标记（它管的是整段，不是只管子句）；"
    "整段确实一个字都没提时间，才填 null；"
    "value 只写数字（元、%、万人都不带单位）；quote 抄原文 20 字以内。只输出 JSON。"
)


# day63：两段各起各的名（正文说"名义增长率"，表格说"增速"），第一版 30 条只对上 7 条。
# 这一步不是"智能"，是**我的同义词词典**——它错了要能改，所以要写在这里而不是塞进 prompt。
class Degraded(RuntimeError):
    """抽取结果塌了（n 远低于常规）。这种结果不许进报告。"""


def ensure_ok(*metas):
    """任一 meta.degraded 为真就抛。调用方在出报告前必须过这一道。"""
    bad = [m for m in metas if m.get("degraded")]
    if bad:
        raise Degraded(
            f"{len(bad)} 个抽取结果 degraded（n={[m.get('n') for m in bad]}，"
            f"tries={[m.get('tries') for m in bad]}）。重跑，或调小分块。"
        )
    return True


_SYN = [
    ("可支配收入", "收入"),
    ("居民", ""),
    ("增速", "增长率"),
    ("名义增长", "增长"),
    ("名义", ""),
    ("人均", ""),
    ("扣除价格因素", ""),
    ("常住", ""),            # day81: 正文"城镇常住人口" vs 表格"城镇人口"
    # day277：统计公报里"年末人口"和"人口"通常指同一个数（都是年末口径）。
    # 只剥"年末"，**不剥"年初"**——年初是另一个时点，剥了就是 day63 那 32 条假矛盾。
    ("年末", ""),
]


def _norm(q: str) -> str:
    q = re.sub(r"[（(][^）)]*[）)]", "", q)
    # day281：`0-15岁` 原来被下面那条正则吃成 `015岁`——数字边界没了，量名失真。
    #        先把"数字-数字"统一成一个连字符，再删别的符号。
    q = re.sub(r"(?<=\d)[\-–—~～至到](?=\d)", "-", q)
    # day111：原来把非汉字一律删掉，"GDP" 归一化后变成 ""——空串会跟所有被剥光的词撞在一起。
    # day281：连字符要留着——它是 `0-15岁` 唯一的边界信息
    q = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9\-]", "", q)
    for a, b in _SYN:
        q = q.replace(a, b)
    return q


# day146：缺年份的哨兵值。之前 _year 里三处硬编码 "?"，另有一处局部 MISS
# 从没用上——同一件事四种写法。
MISS = "?"

def _year(y, value=None) -> str:
    r"""只认 19xx/20xx 的四位数；**和值本身相等的不算年份**。

    day92：模型把 `year` 填成了数值本身（6670），`re.search(r"\d{4}")` 照抄，
    于是 6670 vs 6669 被当成 "6670 年 vs 2024 年" 丢进 other_time，真矛盾消失。
    """
    if y is None or y == "":
        return MISS
    # day224 发现：`` 在 Python 里是 Unicode 词的边界，「2024年末」中"4"和"年"都是词字符，
    # 没有边界 → 匹配失败 → 整年被判成缺失。这就是那 9% 里的一部分。
    m = re.search(r"(?<!\d)(19|20)\d{2}(?!\d)", str(y))
    if not m:
        # day224：季度/半年这类非年度时点。以前一律 MISS，于是「Q3 1240」和「Q3 1340」
        # 被判成"缺年份"塞进 unverified；现在留着当标签比（同一标签才比数值）。
        lab = re.sub(r"\s+", "", str(y))
        if re.fullmatch(r"(Q[1-4]|上半年|下半年|H[12])", lab, flags=re.I):
            return "L:" + lab.upper()
        return MISS
    yv = m.group(0)
    if value is not None:
        try:
            if str(value).strip().replace(",", "") == yv:
                return MISS
        except Exception:
            pass
    return yv


def _cap_for(text: str) -> int:
    """day148：输出预算按材料长度给，不再统一 16000。

    day147 的探针：成功的任务对 cap 不敏感（598/581/643 三档几乎一样），
    失败的任务按 cap 上界计费——cap 2000 的 502 只要 $0.0024，cap 16000 的要 $0.0192。
    所以小材料给小预算：省的是失败时的钱和等待时间，不是"少想一点"。
    """
    n = len(text or "")
    if n <= 600:
        return 3000
    if n <= 2000:
        return 6000
    return 12000


def extract_items(text: str, tag: str, default_year: str | None = None,
                  insist_year: bool = False, max_tokens: int | None = None) -> list[dict]:
    """抽 (quantity, year, value, quote)。

    default_year: **默认 None。别轻易传。**
        传了的话，凡是模型没读到年份的条目都会被盖成这个年份，
        并且 year_from 会从 "missing" 变成 "default"——这会把
        "它没读懂" 改写成 "它读懂了"，进而造出假矛盾（day66/day68 各一次）。
        只有你确认整份材料只有一个年份、且模型确实读不到时，才传。
    """
    """day66：年份由调用者给，条目自己写了才覆盖。

    day65 的教训：让模型"逐条判断属于哪一年"是不可能的——正文抄段首（全对），
    表格抄不到（表头不在切片里）于是整段 null，真矛盾直接失配。
    """
    sys_prompt = SYS
    if insist_year:
        # day106：只在这一轮追问，不改常态 prompt——怕把"读不出就说读不出"逼成编年份。
        sys_prompt += (" 这一遍请特别看年份：材料开头或段落里有 \"2023 年\"/\"2024 年末\"这类字样，"
                       "它管的是整段；没有就填 null，绝对不要猜。")
    if default_year:
        sys_prompt += (
            f" 这段材料整体属于 {default_year} 年：**条目没写年份就用 {default_year}**；"
            f"只有条目原文明确写了别的年份，才写那个年份。"
        )
    msgs = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": f"材料：\n{text}"},
    ]
    # day149：cap 撞顶不是 502，是 finish="length" + 空 content（探针 cap=200 实测）。
    # 撞了就翻倍重试，最多三轮（今天实测 cap=400 也会空，一次翻倍不够）；三轮都空才抛，别让 JSONDecodeError 冒充"材料没问题"。
    cap = max_tokens or _cap_for(text)
    last = None
    for attempt in (1, 2, 3):
        try:
            r, ep, billed = agent_run.call(
                msgs,
                [],
                None,
                ep_name="proxy",
                extra={
                    "max_tokens": cap,
                    "response_format": {"type": "json_schema", "json_schema": SCHEMA},
                },
                timeout=400,
            )
        except RuntimeError as e:
            # day279：网关把"预算全花在思考上"报成 502 空回复，走的是异常不是空 content，
            #         所以 day149 那套翻倍重试**从来没被触发过**。这里补上。
            if "empty reply" in str(e) or "502" in str(e):
                print(f"[items:{tag}#{attempt}] cap={cap} 502 空回复，翻倍重试", file=sys.stderr)
                last = (cap, "502", None)
                cap = min(24000, cap * 2)
                continue
            raise
        ch = r["choices"][0]
        content = ch["message"].get("content") or ""
        u = r.get("usage") or {}
        if content.strip().startswith("{"):
            # day279：只看"以 { 开头"不算成功——半截 JSON 也会以 { 开头，
            #         然后在 json.loads 里炸成 JSONDecodeError，那错误跟"材料没问题"长得一样。
            try:
                body = json.loads(content)
            except json.JSONDecodeError:
                print(f"[items:{tag}#{attempt}] cap={cap} JSON 半截（{len(content)} 字符），翻倍重试",
                      file=sys.stderr)
                last = (cap, "bad_json", u.get("completion_tokens"))
                cap = min(24000, cap * 2)
                continue
            break
        print(f"[items:{tag}#{attempt}] cap={cap} finish={ch.get('finish_reason')} 空回复，翻倍重试",
              file=sys.stderr)
        last = (cap, ch.get("finish_reason"), u.get("completion_tokens"))
        cap = min(24000, cap * 2)
    else:
        raise RuntimeError(
            f"抽取三轮都空（最后 cap={last[0]} finish={last[1]} out={last[2]}）——这是预算/截断问题，不是材料没内容")
    print(
        f"[items:{tag}] n={len(body.get('items') or [])} out={u.get('completion_tokens')} "
        f"cost=${agent_run.metrics(r, 0)['cost']:.6f}",
        file=sys.stderr,
    )
    got = body.get("items") or []
    for it in got:
        if _year(it.get("year")) == MISS:
            if default_year:
                it["year"] = default_year
                it["year_from"] = "doc"
            else:
                it["year_from"] = "missing"
        else:
            it["year_from"] = "item"
    return got


_NUM_UNIT = re.compile(r"\d[\d,\.]*\s*(?:万|亿|%|％|元|人|户|台|个|倍|百分点|吨|亩|家|公里)")


_UNIT_ANY = re.compile(r"万|亿|%|％|元|人|户|台|个|倍|百分点|吨|亩|家|公里")


def estimate_n(text: str) -> int:
    """day95/97：估"这段里最多能抽出几条量"。

    day95 只认"数字紧跟单位"（`9.02 万亿元`），可表格是**单位写在括号里、数字在另一列**，
    于是整张表估成 0，baseline 变 None，塌缩检测整个关掉。
    day97 改成两个都数：行级（同一行既有数字又有单位）+ 行内（数字紧跟单位），取大的。
    """
    inline = len(_NUM_UNIT.findall(text))
    by_line = sum(1 for line in text.splitlines()
                  if re.search(r"\d", line) and _UNIT_ANY.search(line))
    return max(inline, by_line)


def extract_checked(text: str, tag: str, default_year: str | None = None,
                    baseline_n: int | None = None, max_retry: int = 1) -> tuple[list[dict], dict]:
    """带塌缩检测的抽取。n 掉到 baseline 的一半以下就重抽一次，仍塌则标 degraded。"""
    if baseline_n is None:
        est = estimate_n(text)
        # day97：下限直接取"行数/行内匹配"的估计值，别再除三。
        #        除三那次（day95）在 2 行的表格上算出 0，检测直接关掉。
        baseline_n = max(2, est) if est >= 2 else None
    tries, items, degraded = [], [], False
    for attempt in range(max_retry + 1):
        items = extract_items(text, f"{tag}#{attempt + 1}", default_year)
        tries.append(len(items))
        # day97：0.5 太松——真值 2 条时抽到 1 条也算"没塌"。提到 0.7。
        if baseline_n is None or len(items) >= 0.7 * baseline_n:
            degraded = False
            break
        degraded = True
    # day106：塌缩检测只管"条数"，不管"年份全空"。
    #          day105 那段"2024 年末…" B 侧 3/3 年份 None，条数一条不少，检测完全没反应。
    years = sum(1 for it in items if _year(it.get("year"), it.get("value")) != MISS)
    # day108：材料里**根本没有年份字样**时，追问只会白花一次钱（实测 $0.0004/次）。
    _has_year_word = bool(re.search(r"(19|20)\d{2}\s*年|(19|20)\d{2}\s*年末", text))
    if items and years == 0 and max_retry >= 0 and _has_year_word:
        items2 = extract_items(text, f"{tag}#y", default_year, insist_year=True)
        years2 = sum(1 for it in items2 if _year(it.get("year"), it.get("value")) != MISS)
        tries.append(len(items2))
        if years2 > years:
            items = items2
            years = years2
            retried_for_year = True
        else:
            retried_for_year = False
    else:
        retried_for_year = False
    return items, {"n": len(items), "tries": tries, "degraded": degraded,
                   "baseline": baseline_n, "years": years, "year_retry": retried_for_year}


_REGION_PREFIX = ("浙江省", "江苏省", "杭州市", "全国", "中国", "我省", "该省", "本省",
                  # day278：指标对象也算"可以省掉的头"，否则 A 的"地区生产总值增长率"
                  #         永远配不上 B 的"增长率"。只用于 loose/alias，不进 mismatch。
                  "地区生产总值", "国内生产总值", "生产总值")
# day103：时间/口径前缀只给 alias 用，**不进 loose**（loose 会被人当线索，剥多了就是 day63 的 32 条假矛盾）。
_EXTRA_PREFIX = ("全年", "今年", "本年度", "累计", "年末", "年末累计")


def _strip_extra(q: str) -> str:
    for r in _EXTRA_PREFIX:
        if q.startswith(r):
            q = q[len(r):]
    return q


def _tol_of(v) -> float:
    """day88：容差按写出来的小数位算，别再统一 0.01。
    9.01 有两位 → 0.005；6670.0 一位 → 0.05。DAY88 之前 9.01 vs 9.02 被当成"一致"（差 0.01 ≤ 0.01）。"""
    s = repr(float(v))
    dec = len(s.split(".")[1]) if "." in s else 0
    return 0.5 * 10 ** (-min(dec, 6))


def _same(a, b) -> bool:
    return abs(float(a) - float(b)) <= max(_tol_of(a), _tol_of(b))


def _strip_region(q: str) -> str:
    for r in _REGION_PREFIX:
        if q.startswith(r):
            return q[len(r):]
    return q


def compare(a_items, b_items, tag: str = "conflicts", tol_rel: float = 0.0) -> dict:
    """收 items（不是文本）。day64 那个 bug 就是这里收错了类型还不报错。

    `loose`（前缀配对）为什么留着：day300 一度想删——它在我看过的几次运行里全是 `[]`。
    day317 数了 `sandbox/**/*.json`：37 份结果里 5 份非空，其中 3 份抓到
    "人口 6670 vs 年末人口 6669"（严格路径因前缀不同配不上）。
    最想删的功能救回了一条真矛盾。它单独成桶、不并进 `mismatch`。
    """
    assert isinstance(a_items, list), f"compare 收 items，收到 {type(a_items).__name__}"
    assert isinstance(b_items, list), f"compare 收 items，收到 {type(b_items).__name__}"
    # day111：模型会吐出 quantity="" 的条目（"GDP"那条），空量名进 only_b 变成 "" 这种鬼东西。
    A = [it for it in a_items if (it.get("quantity") or "").strip()]
    B = [it for it in b_items if (it.get("quantity") or "").strip()]
    dropped = (len(a_items) - len(A)) + (len(b_items) - len(B))
    if dropped:
        print(f"[compare] 丢掉 {dropped} 条空量名条目", file=sys.stderr)

    ma: dict[str, list[dict]] = {}
    mb: dict[str, list[dict]] = {}
    for it in A:
        ma.setdefault(_norm(it["quantity"]), []).append(it)
    for it in B:
        mb.setdefault(_norm(it["quantity"]), []).append(it)

    pairs, mismatch, other_time, only_a, unverified = [], [], [], [], []
    for k, va in ma.items():
        if k not in mb:
            only_a.append(k)
            continue
        for x in va:
            for y in mb[k]:
                ya, yb = _year(x.get("year"), x.get("value")), _year(y.get("year"), y.get("value"))
                p = {"key": k, "year": ya if ya == yb else f"{ya}/{yb}",
                     "a": x["value"], "b": y["value"],
                     "a_quote": x["quote"], "b_quote": y["quote"]}
                pairs.append(p)
                if ya != MISS and yb != MISS and ya != yb:
                    other_time.append({"key": k, "year_a": ya, "year_b": yb,
                                       "a": x["value"], "b": y["value"]})
                    continue
                if tol_rel > 0 and abs(float(p["a"]) - float(p["b"])) / max(abs(float(p["b"])), 1e-9) <= tol_rel:
                    continue   # 相对容差内：算一致
                if _same(p["a"], p["b"]):
                    continue
                if ya != MISS and yb != MISS:
                    mismatch.append(p)
                else:
                    # day73：B 段无年份时，A 的 2023/2024 两个值都会跟同一个 B 值配对，
                    # 同一句"缺年份"会被说两遍。按 key 聚成一条。
                    # day96：说清楚是哪一侧缺，别让 note 变成"反正缺了点什么"。
                    p["missing"] = "both" if (ya == MISS and yb == MISS) else ("a" if ya == MISS else "b")
                    unverified.append(p)
    only_b = sorted(k for k in mb if k not in ma)

    _merged: dict[str, dict] = {}
    for p in unverified:
        e = _merged.setdefault(p["key"], {
            "key": p["key"], "values_a": [], "values_b": [],
            "note": "有一侧没有年份，无法判断是不是同一时点——不是矛盾，也不是一致",
            "missing": set(),
        })
        ea = {"year": p["year"].split("/")[0], "value": p["a"]}
        if ea not in e["values_a"]:
            e["values_a"].append(ea)
        if p["b"] not in e["values_b"]:
            e["values_b"].append(p["b"])
        e["missing"].add(p.get("missing", MISS))
    for e in _merged.values():
        e["missing"] = "both" if "both" in e["missing"] else "|".join(sorted(e["missing"]))
        # day73：所有 A 值都跟 B 值不等时，给一句弱提示（不是判定）
        # day96：这里还留着 day88 那个 0.01（`hint` 判定），跟着换成 _same。
        if all(not _same(x["value"], b)
               for x in e["values_a"] for b in e["values_b"]):
            e["hint"] = "B 的值跟 A 的任何年份都不相等，值得人工看一眼"
    unverified = list(_merged.values())

    # day88：前缀差异（"浙江省地区生产总值" vs "地区生产总值"）原来静默进 only_a。
    #        只做"宽松配对"单独列出，不并进 mismatch —— day63 剥词剥出 32 条假矛盾的教训。
    _sb: dict[str, list[str]] = {}
    _sb2: dict[str, list[str]] = {}
    for k in only_b:
        _sb.setdefault(_strip_region(k), []).append(k)
        # day103：B 侧的时间前缀（"全年出生人口"）要单独归一化，否则 A 的"出生人口"永远找不到它。
        _sb2.setdefault(_strip_extra(_strip_region(k)), []).append(k)
    loose, alias = [], []
    for k in only_a:
        # day299：`_strip_region` 会把"地区生产总值"整个剥空（day278 把它加进了前缀表），
        #         剥空的 key 让 `_sb` 里查不到任何东西，loose 永远为 []。
        _k0 = _strip_region(k) or k
        _k2s = set(_sb.get(_k0, [])) | set(_sb2.get(_strip_extra(_k0), []))
        for k2 in sorted(_k2s):
            for x in ma[k]:
                for y in mb[k2]:
                    ya, yb = _year(x.get("year"), x.get("value")), _year(y.get("year"), y.get("value"))
                    if ya != MISS and yb != MISS and ya != yb:
                        continue
                    if _same(x["value"], y["value"]):
                        # day103：同值不同名（"人口减少量" vs "全国人口减少量"）。
                        # 不是矛盾、也不是发现——只留一条中性备注，供人看。
                        alias.append({"key_a": k, "key_b": k2, "value": x["value"]})
                        continue
                    loose.append({"key_a": k, "key_b": k2, "year_a": ya, "year_b": yb,
                                  "a": x["value"], "b": y["value"]})

    # day110：`warn` 原来是死字段（恒 null）。接上一个粗判断：
    #         "这份报告里，有多少配对因为缺少确定信息而判不了？"
    #         比例高的时候，`mismatch` 为空不代表一致——把它写在 JSON 里，别只写在 README。
    warn = None
    if not pairs and (only_a or only_b):
        # day111：pairs==0 时上面所有分支都不进，等于"最该提醒的情况最不提醒"。
        warn = (f"两侧没有可配对的量：only_a {len(only_a)} / only_b {len(only_b)}，"
                f"先查同义词表或确认两份材料说的是不是同一件事")
    elif pairs:
        # day110 第二版：50% 那条线是我拍的，五个已知案例一个都没触发——包括"无年份材料"
        #               （unv 1/3 = 33%）。真正该报的不是"比例高"，是"有差异但判不了"。
        unv_ratio = len(unverified) / len(pairs)
        if unverified and not mismatch:
            warn = (f"{len(unverified)}/{len(pairs)} 对配对无法判定（缺年份或一侧为空），"
                    f"而 mismatch 为空——这不代表两份材料一致")
        elif unv_ratio >= 0.5:
            warn = (f"{len(unverified)}/{len(pairs)} 对配对无法判定，结论的可信度低")
        elif len(only_a) + len(only_b) > len(pairs):
            warn = (f"两侧量名对不上：only_a {len(only_a)} / only_b {len(only_b)}，"
                    f"配对数只有 {len(pairs)}，建议先改同义词表")
    return {
        "loose": loose, "alias": alias, "warn": warn,
        "n_a": len(A), "n_b": len(B), "pairs": pairs, "mismatch": mismatch,
        "unverified": unverified,
        "other_time": other_time, "only_a": sorted(set(only_a)),
        "only_b": sorted(set(only_b)), "items_a": A, "items_b": B,
    }


def summary(res: dict) -> str:
    return (
        f"pairs {len(res['pairs'])} mismatch {len(res['mismatch'])} "
        f"unverified {len(res['unverified'])} "
        f"other_time {len(res['other_time'])} only_a {len(res['only_a'])} only_b {len(res['only_b'])}"
    )
