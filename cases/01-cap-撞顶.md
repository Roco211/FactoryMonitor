# 案例 01：输出预算撞顶时，`finish=length` 且正文为空

## 问题
给模型的 `max_tokens` 小于它"想"的长度时，它不报错，只返回空正文。
调用方以为成功（HTTP 200），随后 `json.loads("")` 抛
`JSONDecodeError: Expecting value: line 1 column 1 (char 0)`。

## 复现
材料：`sandbox/day149/boundary.py`，对同一段材料用三个 cap 各跑一次。

## 真实输出（`sandbox/day149/boundary.json`）
```json
{"cap": 200, "finish": "length", "len": 0,   "out": 200, "secs": 4.7, "cost": 0.00014715,
 "head": "", "parse": "JSONDecodeError: Expecting value: line 1 column 1 (char 0)"}
{"cap": 400, "finish": "stop",   "len": 141, "out": 380, "secs": 5.5, "cost": 0.00025515}
{"cap": 800, "finish": "stop",   "len": 138, "out": 349, "secs": 5.2, "cost": 0.00023655}
```

## 结论
- 判断"撞顶"只看 `finish_reason == "length"`，不要看 HTTP 码。
- **失败的调用照样计费**（cap=200 那行 `cost 0.00014715`）。
- cap 给到"通常输出 ×1.5"就够；把 cap 调大买不到"少想"（day147 量过：cap 12000 时输出反而涨 67%）。
