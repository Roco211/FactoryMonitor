# 复现（REPRODUCE）

目标：从零 clone 一份，装好，确认命令可用。**装这一步不需要 API key。**

## 前置
- Python 3.13（实测；3.10+ 未验证）
- 第一次装需要网络（会取 `setuptools` 与 `requests`）

## 三步
```bash
git clone -b checkdoc --depth 1 https://github.com/Roco211/FactoryMonitor
cd FactoryMonitor/checkdoc
python -m pip install -e .
```

## 验证（实测输出，纯净 venv）
```
$ checkdoc --version
checkdoc 0.1.2
$ python -c "import requests; print(requests.__version__)"
2.34.2
$ checkdoc --help
usage: checkdoc [-h] [--version] [--kind {numbers,conflicts}] ...
```

## 装完立刻能验（不需要 key）
```
$ checkdoc --selfcheck
PASS  容差：9.01 vs 9.02 判矛盾
PASS  容差：1 vs 1.0 判一致
PASS  跨年进 other_time
PASS  无年份进 unverified
PASS  城镇/乡村 不误配
PASS  归一化保留城乡

6/6 通过
```
自检只跑纯函数（比对 / 归一 / 单位），不调模型。**故意把 `compare` 换成"永远不报矛盾"时，
它会变红（3/6，rc=1）**——所以它不是"永远绿"的摆设。

## 没有 key 也能复现一次真实结论
仓库里放了一份 `--json` 输出（`cases/example-run.json`，写材料是合成统计文本）。
重放它不调模型：
```
$ checkdoc --replay cases/example-run.json
重放 cases/example-run.json
  n_a=6 n_b=6 pairs=5 mismatch=1 loose=0 alias=1 other_time=0 unverified=0
  落盘时 mismatch=1 → 一致
  ! 城镇人口 94350 vs 94358
```
`落盘时 mismatch=1 → 一致` 这句是自洽检查：用落盘的抽取结果重算，和当时的结论对得上。

## 跑一个案例
```
$ checkdoc cases/04-没漏.md
```
这一步要 model API key。没有 key 时它是"装好了但跑不了"，不是装错。

## 不装也能验的离线部分
```bash
python -c "import checkdoc.conflicts as c; print(c.compare([{'quantity':'GDP','value':'9.01','year':'2024','quote':''}], [{'quantity':'GDP','value':'9.02','year':'2024','quote':''}])['mismatch'])"
```

## 已知坑（都踩过）
1. **仓库根不是包**：`pyproject.toml` 在 `checkdoc/` 子目录里。在仓库根 `pip install -e .` 会报
   `does not appear to be a Python project: neither 'setup.py' nor 'pyproject.toml' found.`
2. **`--no-build-isolation` 在纯净 venv 里会崩**：
   `BackendUnavailable: Cannot import 'setuptools.build_meta'`。
   只有在**已带 setuptools** 的环境（系统 Python、`--system-site-packages` 的 venv）里才能用。
   要离线装，先 `pip install setuptools` 再 `pip install -e . --no-deps --no-build-isolation`。
3. **版本号曾经两处不一致**（`__init__.py` 0.1.0 / `pyproject.toml` 0.1.1）。day213 对齐到 0.1.2，
   守门测试在 `sandbox/day213/test_version.py`。
4. Windows 上文件是 CRLF、clone 后是 LF——按字节比对差"行数个字节"，不是损坏。

## 样例文件在哪（wheel 里有、没有）

`pip install checkdoc` 只装**代码**，`cases/` 不进 wheel（day228 量过：装完在临时目录里
`checkdoc --replay cases/example-run.json` → `rc=2 找不到文件`，只会看到 dist-info 里的 JSON）。

两条路：

1. **clone 仓库**（能拿全，还能读案例原文）：
   `git clone -b checkdoc https://github.com/Roco211/FactoryMonitor`
2. **只用 wheel**：自己准备一份 `--json` 输出，或从仓库把 `cases/example-run.json` 拷过来。

缺文件时 CLI 会把仓库地址打给你看，不再只说一句"找不到文件"。
