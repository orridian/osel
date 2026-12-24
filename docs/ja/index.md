# OSEL 日本語

!!! warning "コミュニティ翻訳 — 機械支援による翻訳で、ネイティブスピーカーのレビュー待ちです。英語版が正式版です"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英語のトップページ：[Home](../index.md) · レビューへの協力方法：[Translations](../translations.md)

osel は、再現可能でローカルファースト（local-first）な評価（evaluation）ツールです。評価を実行し、run record を保存し、対応のある信頼区間（paired confidence interval）で 2 つの実行を比較します。

## 翻訳済みのページ

- [クイックスタート（Quick start）](quickstart.md)
- [授業用ノートブック（Teaching）](teaching.md)
- [授業用ノートブック（Jupyter、日本語の説明）](https://github.com/orridian/osel/blob/main/examples/notebooks/ja/is-my-model-really-better.ipynb)

## README のクイックスタート

Python 3.10 以上が必要です。`pip install osel` でツールがインストールされます。同梱のサンプルを実行するには、リポジトリを clone してください：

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

期待される結果は [examples/quickstart/README.md](https://github.com/orridian/osel/blob/main/examples/quickstart/README.md) に記載され、CI で検証されています。

終了コード（exit code）：`0` 正常 · `1` リグレッション検出 · `2` 入力が無効 · `3` 内部エラー。

うまく動きましたか？[I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml) のチェックインで 30 秒で教えてください。osel にはテレメトリがないため、知る方法はこれだけです。プロジェクトで使っていますか？[ADOPTERS.md](https://github.com/orridian/osel/blob/main/ADOPTERS.md) をご覧ください。
