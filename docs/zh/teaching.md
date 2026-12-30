# 教学："我的模型真的更好吗？"

!!! warning "社区翻译 —— 机器辅助翻译，等待母语者审校；以英文版为准"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英文原文：[Teaching](../teaching.md) · 如何帮忙审校：[Translations](../translations.md)

一个免费、自包含的 45 分钟课堂 notebook，适用于大学的 ML/NLP 课程。它可以在 Colab 或任何 Jupyter 环境中运行，只需要 Python 标准库和 `osel`（matplotlib 可选），并且所有模拟都设置了随机种子（seed），所以全班看到的数字完全相同。

[在 Colab 中打开（中文说明版）](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/zh/is-my-model-really-better.ipynb)
· [在 GitHub 上查看](https://github.com/orridian/osel/blob/main/examples/notebooks/zh/is-my-model-really-better.ipynb)
· [英文原版](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/is-my-model-really-better.ipynb)

Colab 链接格式为
`https://colab.research.google.com/github/orridian/osel/blob/main/<path-to-notebook>`；把 `main` 换成一个标签（tag，例如 `v0.1.0a5`）即可为一个学期固定版本。

## 学习目标

学完后，学生能够：

1. 解释为什么两个模型各自的置信区间重叠，并不能说明两个模型一样好。
2. 运行并解读精确 McNemar 检验（exact McNemar test）以及准确率差值的配对区间（paired interval）。
3. 利用翻转（不一致，discordant）的题目判断差异有多强。
4. 通过模拟估计给定规模的基准测试（benchmark）检测到真实差距的频率（统计功效，power）。
5. 用 Holm 方法校正多重比较。
6. 说明这些方法背后的假设以及它们何时失效。

## 建议时间安排（45 分钟）

| 章节 | 分钟 |
|---|---|
| 1. 两个模型，72% vs 69% | 5 |
| 2. 非配对 vs 配对 | 8 |
| 3. 精确 McNemar 与配对区间 | 10 |
| 4. 翻转的题目 | 5 |
| 5. 小型基准与统计功效 | 8 |
| 6. 多个指标与 Holm | 5 |
| 8. 假设 | 4 |
| 7. 练习 | 作业或上机 |

## 给教师的说明

- 整个 notebook 几秒钟即可运行完毕；第一个单元格会从 PyPI 安装 `osel`。
- 练习答案在每道练习下方折叠的代码单元格中。
- 先修知识：二项分布和置信区间的概念。
- 第 5 节最值得讨论：在 HumanEval 规模的基准（164 道题）上，真实的 5 个百分点提升只有大约四分之一的概率被检测到。
- 如需更长的实操课程（meetup、训练营、公司内训），请参见 90 分钟的[工作坊（Workshop）](../workshop.md)材料：幻灯片、三个带答案的练习 notebook 和讲师指南（英文）。
- 想用真实运行进一步学习，请参见 [Compare two lm-evaluation-harness runs](../howto-lm-eval.md) 和 [Comparing runs & statistics](../statistics.md)（英文）。
