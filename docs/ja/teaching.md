# 授業：「このモデルは本当に良くなったのか？」

!!! warning "コミュニティ翻訳 — 機械支援による翻訳で、ネイティブスピーカーのレビュー待ちです。英語版が正式版です"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英語の原文：[Teaching](../teaching.md) · レビューへの協力方法：[Translations](../translations.md)

大学の ML/NLP の授業向けの、無料で自己完結した 45 分の授業用ノートブックです。Colab や任意の Jupyter 環境で動き、必要なのは Python 標準ライブラリと `osel` だけです（matplotlib は任意）。すべてのシミュレーションは乱数シード（seed）が固定されているので、クラス全員が同じ数字を見ることができます。

[Colab で開く（日本語版）](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/ja/is-my-model-really-better.ipynb)
· [GitHub で見る](https://github.com/orridian/osel/blob/main/examples/notebooks/ja/is-my-model-really-better.ipynb)
· [英語の原版](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/is-my-model-really-better.ipynb)

Colab のリンク形式は
`https://colab.research.google.com/github/orridian/osel/blob/main/<path-to-notebook>` です。
`main` をタグ（例：`v0.1.0a5`）に置き換えると、学期中のバージョンを固定できます。

## 学習目標

終了時に、学生は次のことができるようになります：

1. 各モデルの信頼区間が重なっていても、2 つのモデルが同等であることは示されない理由を説明する。
2. 正確 McNemar 検定（exact McNemar test）と、正解率の差に対する対応のある区間（paired interval）を実行し、解釈する。
3. 結果が入れ替わった（不一致、discordant）問題を使って、差がどれほど強いかを判断する。
4. ある規模のベンチマーク（benchmark）が実際の差をどれくらいの頻度で検出できるか（検出力、power）をシミュレーションで推定する。
5. Holm の方法で多重比較を補正する。
6. これらの手法の前提と、それが成り立たない場合を説明する。

## 推奨の時間配分（45 分）

| セクション | 分 |
|---|---|
| 1. 2 つのモデル、72% vs 69% | 5 |
| 2. 対応なし vs 対応あり | 8 |
| 3. 正確 McNemar 検定と対応のある区間 | 10 |
| 4. 入れ替わった問題 | 5 |
| 5. 小さなベンチマークと検出力 | 8 |
| 6. 複数のメトリクスと Holm | 5 |
| 8. 前提 | 4 |
| 7. 演習 | 宿題または演習 |

## 教員向けメモ

- ノートブック全体は数秒で実行できます。最初のセルで PyPI から `osel` をインストールします。
- 演習の解答は、各演習のすぐ下の折りたたまれたコードセルにあります。
- 前提知識：二項分布と信頼区間の考え方。
- セクション 5 が最も議論を呼びます：HumanEval 規模のベンチマーク（164 問）では、実際に 5 ポイントの改善があっても検出されるのはおよそ 4 回に 1 回です。
- より長いハンズオン（勉強会、ブートキャンプ、社内研修）には、90 分の[ワークショップ（Workshop）](../workshop.md)キットをご覧ください：スライド、解答付きの演習ノートブック 3 つ、ファシリテーターガイド（英語）。
- 実際の実行でさらに学ぶには、[Compare two lm-evaluation-harness runs](../howto-lm-eval.md) と [Comparing runs & statistics](../statistics.md)（英語）をご覧ください。
