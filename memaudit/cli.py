import argparse
import json
import sys

from . import VERSION, checks


def main(argv=None):
    ap = argparse.ArgumentParser(prog="memaudit")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--claims", action="store_true", help="调模型逐条判'做了什么'的证据")
    ap.add_argument("--dump", default=None, help="把整份结果另存 JSON")
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args(argv)
    r = checks.run(None)
    if a.claims:
        from . import claims as cl
        jp = checks.ROOT / "journal" / r["journal"]
        r["claims"] = cl.ask(checks.read(jp), checks.journal_facts(jp)["artifacts"])
        # day161：空数组和"没可疑"分不开了，让模型自报它到底看了几条
        r["audited"] = cl.LAST.get("audited")
    if a.dump:
        import pathlib
        pathlib.Path(a.dump).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.dump).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"对账 {r['journal']}")
        print(f"  audited={cl.LAST.get('audited', '?')}" if False else "        print(f\"对账 {r['journal']}\")")
        for x in r["ok"]:
            print(f"  ok   {x}")
        for x in r["issues"]:
            print(f"  !!   {x}")
        for c in r.get("claims") or []:
            print(f"  [{c['verdict']:7}] {c['claim'][:38]:40} | {c.get('why', '')[:30]}")
        if r.get("claims") is not None:
            print(f"  [audited] {r.get('audited')} 条声称 / 判出 {len(r['claims'])} 条可疑")
        if not r["issues"]:
            print("  没发现对不上的地方")
    return 1 if r["issues"] else 0
