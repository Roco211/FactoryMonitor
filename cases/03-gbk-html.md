# 案例 03：GBK 编码的 `.html` 被静默读成乱码

## 问题
`.txt` 分支早就"先 utf-8 再 gbk"（day83）。**`.html` 分支没被覆盖**，
仍然 `read_text(encoding="utf-8", errors="replace")`：
字节读坏 → 22 个乱码字 → 抽不出式子 → 报"这是正常结果，不是故障"。

## 复现
```
python -c "import pathlib;pathlib.Path('p.html').write_bytes('<p>营收 1240 万，同比增长 18%</p>'.encode('gbk'))"
PYTHONPATH=packages\checkdoc python -m checkdoc.cli p.html --max-chars 400
```

## 真实输出（修之前）
```
读入 22 字
抽出 0 条式子
抽不出式子（这份材料里没有能验算的等式）
```
33 字节的文件被读成 22 个字——原文 18 个字，多出来的 4 个是替换符。

## 修之后
`_decode()` 一处兜底（utf-8 → gbk → gb18030），txt/html 共用：
```
读入 18 字
抽出 0 条式子
```
换成带算式的 GBK 页面（`page_eq.html`，60 字节）：
```
读入 37 字
抽出 1 条式子
[diag] 7.6s 调用 2 次 出 417 token
{"n_eq": 1, "n_checked": 1, "false": []}
```

## 结论
- 同一个坑（编码）修了一个分支就以为修完了，**另一支继续烂了 100 天**。
- 判据：读入字数 ≠ 文件字节数太多时先怀疑编码。33 字节 → 22 字，就已经可疑。
