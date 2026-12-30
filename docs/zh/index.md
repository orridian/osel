# OSEL 中文

!!! warning "社区翻译 —— 机器辅助翻译，等待母语者审校；以英文版为准"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英文首页：[Home](../index.md) · 如何帮忙审校：[Translations](../translations.md)

osel 是一个可复现、本地优先（local-first）的评估（evaluation）工具：运行评估、保存运行记录（run record），并用配对置信区间（paired confidence interval）比较两次运行。

## 已翻译的页面

- [快速上手（Quick start）](quickstart.md)
- [教学：课堂 notebook（Teaching）](teaching.md)
- [课堂 notebook（Jupyter，中文说明）](https://github.com/orridian/osel/blob/main/examples/notebooks/zh/is-my-model-really-better.ipynb)

## README 快速上手

需要 Python 3.10+。`pip install osel` 会安装该工具；要运行仓库自带的示例，请克隆仓库：

```bash
git clone https://github.com/orridian/osel.git && cd osel
pip install .
cd examples/quickstart
osel dataset validate data.jsonl
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
osel compare baseline.json current.json
osel check --baseline baseline.json --current current.json   # exits 1: v2 regressed
```

预期结果记录在 [examples/quickstart/README.md](https://github.com/orridian/osel/blob/main/examples/quickstart/README.md) 中，并在 CI 中验证。

退出码（exit code）：`0` 正常 · `1` 检测到回归（regression） · `2` 输入无效 · `3` 内部错误。

运行成功了吗？用 30 秒通过 [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml) 告诉我们。osel 没有遥测（telemetry），这是我们得知的唯一途径。在项目中使用它？请看 [ADOPTERS.md](https://github.com/orridian/osel/blob/main/ADOPTERS.md)。
