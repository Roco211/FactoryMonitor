"""checkdoc：对一份文档做数值验算与矛盾检查。

day76：原来没有这个文件，`checkdoc.__path__` 里除了包目录还挂着一个
`__editable__.checkdoc-0.1.0.finder.__path_hook__` —— 它是 PEP 420 命名空间包，
能 import，但没有 `__version__`，也不会被 `pip show -f` 正常列出来。
"""
__version__ = "0.1.8"

# 唯一真相：pyproject 用 dynamic 从这里读，`checkdoc --version` 也从这里读。
