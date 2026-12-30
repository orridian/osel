# クイックスタート（Quick start）

!!! warning "コミュニティ翻訳 — 機械支援による翻訳で、ネイティブスピーカーのレビュー待ちです。英語版が正式版です"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    英語の原文：[Quick start](../quickstart.md) · レビューへの協力方法：[Translations](../translations.md)

!!! danger "config はコードを実行できます — 信頼できる config だけを実行してください"
    osel の config では Python 関数（`system:`）やカスタムメトリクス（metric）を指定でき、osel はその**コードをあなたの権限で import して実行します**。osel には**サンドボックス（sandbox）がありません**。他人の config を実行することは、その人のスクリプトを実行することと同じです。知らない人の config は実行せず、secrets にアクセスできる CI ジョブで信頼できない config を実行しないでください。

## インストール

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install osel
osel --version
```

## サンプルを実行する

```bash
git clone https://github.com/orridian/osel.git
cd osel/examples/quickstart
osel dataset validate data.jsonl
```

```text
VALID: data.jsonl: 10 examples, identity sha256:d989320b...
```

ベースライン（baseline、モデル v1）と候補（candidate、モデル v2）を実行します：

```bash
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
```

各実行は表を出力します：平均（mean）、信頼区間（confidence interval）、採点されたサンプル数、エラー数、そして高い方が良いのか低い方が良いのか。各実行は `.osel/runs/` にも保存されます。

2 つを比較します：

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

`n` 列は、メトリクスごとに両方の実行で採点されたサンプル数です。"CI includes 0"（信頼区間が 0 を含む）とは、サンプルが 10 個しかないため、95% の信頼水準ではこの低下をノイズと区別できないという意味です。実際の判断にはもっと多くのサンプルを使ってください。警告も同じことを述べ、2 つのメトリクスを同時に確認すると誤警報の可能性が高まることを注意しています。[統計（statistics）](../statistics.md)を参照してください。

CI と同じようにゲートをかけます：

```bash
osel check --baseline baseline.json --current current.json
echo $?    # 1 = regression detected
# PowerShell: Write-Output $LASTEXITCODE
osel check --baseline baseline.json --current current.json --tolerance 0.25
echo $?    # 0 = within tolerance
# PowerShell: Write-Output $LASTEXITCODE
```

bash と zsh では `$?` に終了コード（exit code）が入ります。PowerShell では `$?` は `True` か `False` なので、コメントにあるとおり `$LASTEXITCODE` を読んでください。

デフォルトでは、`osel check` は平均が*少しでも*下がると失敗します。ノイズの範囲内の低下でも同様です。対応のある区間（paired interval）も 0 を除外する場合にだけ失敗させるには、`--require-ci` を付けます。この 10 サンプルのデータセットでは、低下がノイズと区別できないため成功します：

```bash
osel check --baseline baseline.json --current current.json --require-ci
echo $?    # 0
# PowerShell: Write-Output $LASTEXITCODE
```

## 自分のデータを使う

1. JSONL データセットを書きます：1 行に 1 つ `{"id": "...", "input": ..., "reference": ...}`（[schema](../dataset-schema.md)）。
2. 予測を 1 行に 1 つ `{"id": "...", "output": ...}` として出力する**か**、`system:` で Python 関数を指定します（[config](../config.md)）。
3. `osel eval run your-config.yaml`。

## うまく動きましたか？

[I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml) のチェックインで 30 秒で教えてください。osel にはテレメトリ（telemetry）がないため、役に立ったかを知る方法はこれだけです。任意であり、公開されます。
