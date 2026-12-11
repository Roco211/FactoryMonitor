"""day177：不用 LLM 的那一层——把「做了什么」切成声称，只标"有没有痕迹"。

它不判断对错。它回答三个可机械检查的问题：
1. 这条声称提到的路径，在盘上存在吗？
2. 这一天的正文里贴了几段代码/输出块？（0 段 = 全凭嘴）
3. 声称数 vs 产物数，差多少？

**这一层永远不需要 key**，所以它是 memaudit 的地板。
"""
import pathlib
import re

PATH_RE = re.compile(r"`([^`\n]+\.(?:py|json|md|txt|jsonl|ps1|js))`")
SEC = re.compile(r"^##\s*(.+)$", re.M)


def sections(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = SEC.match(line)
        if m:
            cur = m.group(1).strip()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def claims_of(text):
    """「做了什么」里以 - / 数字. 开头的行 = 一条声称。"""
    sec = sections(text)
    body = next((v for k, v in sec.items() if "做了什么" in k), "")
    # day177 v3：v2 把子项目也当成声称（"正常 → ..."），5 条里 3 条是子项。
    #            只收**顶格**的项目。
    return [re.sub(r"^(?:[-*]|\d+\.)\s*", "", l).strip()
            for l in body.splitlines() if re.match(r"^(?:[-*]|\d+\.)\s+", l)]


def audit(text, root="."):
    cl = claims_of(text)
    blocks = re.findall(r"```[a-zA-Z]*\n([\s\S]*?)```", text)
    sec = sections(text)
    art = sec.get("今天的产物", "")
    # day179 v4：产物清单里 `blocks=1` 这种说明文字也被当成路径了（误报"产物缺失"）。
    #            只收像路径的：带分隔符或以扩展名结尾。
    arts = [a for a in re.findall(r"`([^`]+)`", art)
            if ("/" in a or "\\" in a or re.search(r"\.[A-Za-z0-9]{1,5}$", a))]
    # day177 v2：v1 只认反引号里的完整路径，结果我大多数声称"无路径"——
    #            可我明明在「今天的产物」里写了文件名。加"产物 basename 出现在声称里"这条。
    base = {a: pathlib.Path(a).name for a in arts}
    rows = []
    for c in cl:
        paths = PATH_RE.findall(c)
        st = [(q, (pathlib.Path(root) / q).exists()) for q in paths]
        hit = [a for a, b in base.items() if b and b in c]
        via = "path" if any(e for _, e in st) or hit else None
        st = st + [(a, True) for a in hit]
        # day181 v5：路径对不上时，看声称里的长词组能不能在「命令原文」块里找到。
        #            「加分支」「量体积」这类动作没有名词，任何匹配都救不了。
        if not st and blocks:
            for w in re.findall(r"[\u4e00-\u9fa5]{3,}", c)[:2]:
                if any(w in b for b in blocks):
                    st = [(f"<原文命中 {w}>", True)]
                    via = "block"
                    break
        rows.append({"claim": c[:80], "paths": st, "via": via,
                     # 只要有一条路径对得上就算"有痕迹"：`checks.py` 这种半截名
                     # 在根目录对不上，但同一行还有完整路径。
                     "traced": any(e for _, e in st)})
    return {
        "claims": len(cl),
        "traced": sum(1 for r in rows if r["traced"]),
        "no_path": sum(1 for r in rows if not r["paths"]),
        "blocks": len(blocks),
        "artifacts": len(arts),
        "missing_artifacts": [a for a in arts
                              if not (pathlib.Path(root) / a).exists()
                              and not a.startswith(("http", "\"", "`"))],
        "rows": rows,
    }


if __name__ == "__main__":
    import json
    import sys
    for f in sys.argv[1:]:
        fp = pathlib.Path(f)
        if not fp.exists():
            print(f"== {f}: 文件不存在")
            continue
        t = fp.read_text(encoding="utf-8")
        r = audit(t)
        vias = {}
        for row in r["rows"]:
            vias[row["via"]] = vias.get(row["via"], 0) + 1
        print(f"== {f}: claims={r['claims']} traced={r['traced']} "
              f"via={{{', '.join(f'{k}:{v}' for k, v in vias.items())}}} "
              f"no_path={r['no_path']} blocks={r['blocks']} artifacts={r['artifacts']}")
        if r["missing_artifacts"]:
            print("   产物缺失:", r["missing_artifacts"])
