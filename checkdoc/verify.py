import sys, json, re, pathlib
from . import llm as agent_run  # day77：包内自带，不再依赖工作区
from .llm import same_num

SCHEMA = {"name":"eq","schema":{"type":"object","properties":{
    "results":{"type":"array","items":{"type":"object","properties":{
        "id":{"type":"integer"},"stated":{"type":"string"},
        "computed":{"type":"string"},"ok":{"type":"boolean"}},
        "required":["id","stated","computed","ok"],"additionalProperties":False}}},
    "required":["results"],"additionalProperties":False},"strict":True}

NUM = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")

# day82：原来只看"绝对值 > 1"，于是"下降 0.9%"、"CPI 涨 0.2%" 这种小数值一律抠不出来。
#        改成按单位判：式子带 %/‰/百分点/倍 时不再跳过小数。
_SMALL_UNITS = ("%", "‰", "百分点", "个百分点", "倍")


def firstnum(s):
    small_ok = any(u in (s or "") for u in _SMALL_UNITS)
    for x in NUM.findall(s or ""):
        if small_ok or abs(float(x.replace(",", ""))) > 1.0001:
            return x
    return None

def _result_num(computed):
    """day85：模型给的 computed 常常是整条算式《3.2% + 1.9% = 5.1%》，
    以前 firstnum 取的是**第一个**数（3.2），于是"模型说对"的式子全被记成可疑。
    改成取最后一个 = / ≈ 之后的那个数。"""
    tail = re.split(r"[=≈]", str(computed or ""))[-1]
    t = tail.strip()
    # day153：day152 撞见模型把 computed 写成 `'.1240?'`，`firstnum` 从里面抠出 1240，
    #         于是"数字碰巧对上"被记成 ok=True —— 那不是验算，是字符串巧合。
    #         现在要求"算出来的那个数"必须**顶格出现在结果位置**：
    #         有 `=`/`≈` 就取最后一个之后，没有就整串，但必须以数字（或正负号）开头。
    #         老数据里 `'14.0884%'`、`'37.0968%'` 这种"只给结果"的写法仍然放行。
    if not re.match(r"[-+]?\d", t):
        return None
    return firstnum(t) or firstnum(computed)

def _call(eqs):
    body = "\n".join(f"{i+1}. {e}" for i, e in enumerate(eqs))
    msgs = [{"role":"system","content":"你是审计员。逐个验算给的式子，算出实际值，判断写着的值对不对。只输出 JSON。"},
            {"role":"user","content":f"下面有 {len(eqs)} 个待验算式：\n{body}"}]
    r, ep, billed = agent_run.call(msgs, [], None, ep_name="proxy",
        extra={"max_tokens":16000,"response_format":{"type":"json_schema","json_schema":SCHEMA}}, timeout=400)
    return json.loads(r["choices"][0]["message"].get("content") or "{}").get("results", [])

def verify(eqs, offset=0, depth=0):
    rows = _call(eqs)
    if not rows and len(eqs) > 1:
        mid = len(eqs)//2
        return verify(eqs[:mid], offset, depth+1) + verify(eqs[mid:], offset+mid, depth+1)
    out = []
    for x in rows:
        y = dict(x); y["key"] = offset + x["id"]
        y["stated_orig"] = eqs[x["id"]-1] if 0 < x["id"] <= len(eqs) else None
        out.append(y)
    return out

def audit(rows):
    """day62 重写：拿「等号右边」当阈值依据（day61 的 audit 拿式子里第一个数，8 条全报可疑）。
    容差由「写出来的那个数打印了几位小数」决定，不写死。"""
    fixed, suspect, unparsed = [], [], []
    for r in rows:
        stated = r.get("stated") or ""
        lhs = r.get("stated_orig") or ""
        rhs = lhs.split("=")[-1] if "=" in lhs else lhs
        try:
            a = float(firstnum(rhs))
            b = float(_result_num(r.get("computed")))
        except (TypeError, ValueError):
            # day75：抠不出数就别判。以前这里是 continue，式子静默消失
            r["ok"] = None
            r["reason"] = "unparsed"
            unparsed.append(r["key"])
            continue
        dec = len(re.search(r"\.(\d+)", str(stated)).group(1)) if re.search(r"\.(\d+)", str(stated)) else 0
        tol = 0.5 * (10 ** (-dec)) if dec else 0.5
        if (not r["ok"]) and abs(a - b) <= tol:
            fixed.append(r["key"])
        if r["ok"] and abs(a - b) > tol:
            suspect.append((r["key"], a, b))
    return fixed, suspect, unparsed


EQS = [
 "712 + 528 = 1,240","712 ÷ 1,240 = 57.4%","528 ÷ 1,240 = 42.6%",
 "1,090 + 1,340 + 1,240 = 3,620","Q3 环比 (1,240-1,340)÷1,340 = +9%",
 "486 ÷ 3,620 = 13.4%","1,090 + 1,340 + 1,180 = 3,620","1,051 × 1.18 = 1,240",
 "31.2% - 29.8% = 1.4 个百分点","(1,240-1,051) ÷ 1,051 = +18%",
 "3,620 ÷ (1,090+1,340+1,240) = 100%","1,180 ÷ 1.18 = 1,000",
 "1,240 ÷ 1.09 = 1,137.6","1,340 × 1.09 = 1,460.6","528 ÷ 0.426 = 1,239.4",
 "712 ÷ 0.574 = 1,240.4","486 ÷ 0.134 = 3,626.9","3,620 - 1,090 - 1,340 = 1,190",
 "3,610 - 1,090 - 1,340 = 1,180","1,240 - 1,180 = 60",
]

if __name__ == "__main__":
    rows = verify(EQS)
    keys = [r["key"] for r in rows]
    print(f"条数={len(rows)} 唯一键={len(set(keys))}")
    print("false:", [r["key"] for r in rows if not r["ok"]])
    fixed, suspect, unparsed = audit(rows)
    print("复核改判 false→true:", fixed or "无")
    print("可疑 true（数值差超容差）:", suspect or "无")
    print("抠不出数（unparsed）:", unparsed or "无")
    json.dump({"rows": rows, "fixed": fixed, "suspect": suspect},
              open(str(pathlib.Path.cwd() / "verify_result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps({"spent": agent_run.spent()}, ensure_ascii=False))
