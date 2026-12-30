# 快速上手（Quick start）

!!! warning "社区翻译 —— 机器辅助翻译，等待母语者审校；以英文版为准"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英文原文：[Quick start](../quickstart.md) · 如何帮忙审校：[Translations](../translations.md)

!!! danger "配置文件可以执行代码 —— 只运行你信任的配置"
    osel 配置可以指定一个 Python 函数（`system:`）或自定义指标（metric），osel 会**以你的权限导入并运行这些代码**。osel **没有沙箱（sandbox）**。运行别人的配置就等于运行别人的脚本。不要运行陌生人的配置，也不要在能访问密钥（secrets）的 CI 任务中运行不可信的配置。

## 安装

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install osel
osel --version
```

## 运行示例

```bash
git clone https://github.com/orridian/osel.git
cd osel/examples/quickstart
osel dataset validate data.jsonl
```

```text
VALID: data.jsonl: 10 examples, identity sha256:d989320b...
```

运行基线（baseline，模型 v1）和候选（candidate，模型 v2）：

```bash
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
```

每次运行都会打印一张表：均值（mean）、置信区间（confidence interval）、参与评分的样本数、错误数，以及该指标是越高越好还是越低越好。每次运行也会保存在 `.osel/runs/` 下。

比较两次运行：

```bash
osel compare baseline.json current.json
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8000    0.6000   -0.2000     10         [-0.5000, 0.0000]  DEGRADED (CI includes 0)
  token_f1            0.8000    0.7333   -0.0667     10         [-0.1342, 0.0000]  DEGRADED (CI includes 0)

  warnings:
    - metric 'exact_match': only 10 paired examples; bootstrap intervals are unreliable below 30
    - metric 'token_f1': only 10 paired examples; bootstrap intervals are unreliable below 30
    - 2 metrics compared, each at 95% confidence: if nothing really changed, the chance that at least one interval excludes 0 by noise alone is about 9.8% (if metrics were independent; up to 10.0% otherwise). Decide on one primary metric in advance.
```

`n` 列表示每个指标在两次运行中都被评分的样本数。"CI includes 0"（置信区间包含 0）表示：只有 10 个样本时，在 95% 置信水平下无法把这次下降与噪声区分开。做真实决策时请使用更多样本。警告信息说的是同一件事，并提醒你同时检查两个指标会提高误报的概率。参见[统计说明（statistics）](../statistics.md)。

像 CI 一样做门禁检查：

```bash
osel check --baseline baseline.json --current current.json
echo $?    # 1 = regression detected
# PowerShell: Write-Output $LASTEXITCODE
osel check --baseline baseline.json --current current.json --tolerance 0.25
echo $?    # 0 = within tolerance
# PowerShell: Write-Output $LASTEXITCODE
```

在 bash 和 zsh 中，`$?` 保存退出码（exit code）。在 PowerShell 中，`$?` 是 `True` 或 `False`，因此应读取 `$LASTEXITCODE`，如注释所示。

默认情况下，`osel check` 在均值出现*任何*下降时都会失败，即使下降仍在噪声范围内。若只想在配对区间（paired interval）也排除 0 时才失败，请加上 `--require-ci`。在这个 10 个样本的数据集上它会通过，因为这次下降无法与噪声区分：

```bash
osel check --baseline baseline.json --current current.json --require-ci
echo $?    # 0
# PowerShell: Write-Output $LASTEXITCODE
```

## 使用你自己的数据

1. 编写 JSONL 数据集：每行一个 `{"id": "...", "input": ..., "reference": ...}`（[schema](../dataset-schema.md)）。
2. 生成预测结果，每行一个 `{"id": "...", "output": ...}`，**或者**让 `system:` 指向一个 Python 函数（[config](../config.md)）。
3. `osel eval run your-config.yaml`。

## 运行成功了吗？

用 30 秒通过 [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml) 告诉我们。osel 没有遥测（telemetry），这是我们得知它帮到了别人的唯一途径。这完全是可选的，并且是公开的。
