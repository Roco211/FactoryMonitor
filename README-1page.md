# checkdoc（一页版）


> 三份东西，按长度排：这份（**最短，5 分钟**）
> → [`docs/THREE-PAGES.md`](docs/THREE-PAGES.md)（三页：做了什么 / 凭什么信 / 做不到什么）
> → [`README.md`](README.md)（长版：每个坑的来龙去脉）。

**把中文材料里的数字拿出来验算，只说两件事：哪条对不上、哪条算不出来。**

## 它是什么
一份中文材料（财报、统计公报、经营分析）里有很多"两个数之间的关系"：
`712 + 528 = 1240`、`毛利率 37.5%`、`同比增长 18%`。
checkdoc 把它们抽出来，逐条用代码算，再让模型对一遍上下文。

## 装
```
cd checkdoc            # 本地是 packages\checkdoc；GitHub 上是仓库根的 checkdoc/
pip install -e .
```
（别照抄 `pip install -e packages\checkdoc`——那只是我本机的相对路径，
别人 clone 下来没有 `packages/` 这一层。）

## 跑一次
```
checkdoc 材料.txt --max-chars 400
# 没装成功时：python -m checkdoc.cli 材料.txt --max-chars 400
```
输出四段：`n_eq`（抽出几条）、`n_checked`（算了几条）、`false`（算错的）、`suspect`（可疑的）。

## 它不做什么
- 不判断材料真假，只判断**内部数字自不自洽**。
- 材料里只有孤零零一个数（没有基数、没有增速），它会说"抽不出式子"——**那是正常结果**。
- 不认新闻稿：散文里的数字之间没有算式关系。

## 四个案例（都带原样输出）
- [`cases/01-cap-撞顶.md`](cases/01-cap-撞顶.md)：预算不够时正文为空，但计费已发生
- [`cases/02-day-差2.md`](cases/02-day-差2.md)：检查器自己崩在缺文件上
- [`cases/03-gbk-html.md`](cases/03-gbk-html.md)：GBK 页面被静默读成乱码
- 案例 04（空数组）：**未能稳定复现**，见 [`cases/README.md`](cases/README.md)

## 能力边界（写在这里，免得别人白试）
- 只抽"同句/相邻句"里的算式，跨段落的推算不做。
- `--cross-sentence` 默认关。
- 判断"有没有"，不判断"真不真"——贴一段编的输出，自查也能过。

## 成本
一次 1–3 美分（长表 5 次左右）。`--max-chars` 调小能省钱，但会截断材料。
