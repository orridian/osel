---
title: "দ্রুত শুরু: কয়েকটি কমান্ডে দুটি evaluation run তুলনা করুন"
description: "osel ইনস্টল করুন, সঙ্গে দেওয়া উদাহরণটি চালান, paired confidence interval দিয়ে দুটি run তুলনা করুন এবং regression হলে build fail করান।"
---

# দ্রুত শুরু

> অনুবাদ: 2026-12-30। মূল ইংরেজি পেজ: [Quick start](../../quickstart.md)।

!!! danger "Config কোড চালাতে পারে — শুধু বিশ্বাসযোগ্য config-ই চালান"
    একটি osel config Python function (`system:`) বা custom metric-এর নাম দিতে পারে, এবং osel **আপনার user account-এর সমস্ত access ব্যবহার করে সেই কোড import করে চালায়**। osel-এর **কোনো sandbox নেই**। অন্যের config চালানো মানে তার script চালানোর মতোই। অপরিচিতদের config চালাবেন না, আর secret-এ access আছে এমন CI job-এ অবিশ্বস্ত config চালাবেন না।

## ইনস্টল

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install osel
osel --version
```

## উদাহরণটি চালান

```bash
git clone https://github.com/orridian/osel.git
cd osel/examples/quickstart
osel dataset validate data.jsonl
```

```text
VALID: data.jsonl: 10 examples, identity sha256:d989320b...
```

Baseline (model v1) ও candidate (model v2) চালান:

```bash
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
```

প্রতিটি run একটি table ছাপে: mean, confidence interval, কয়টি example score পেয়েছে, কয়টি error, এবং বেশি না কম কোনটি ভালো। প্রতিটি run `.osel/runs/`-এর নিচেও save হয়।

দুটি তুলনা করুন:

```bash
osel compare baseline.json current.json
```

```text
  metric            baseline   current     delta      n             paired 95% CI  result
  exact_match         0.8000    0.6000   -0.2000     10         [-0.5000, 0.0000]  DEGRADED (CI includes 0)
  token_f1            0.8000    0.7333   -0.0667     10         [-0.1342, 0.0000]  DEGRADED (CI includes 0)
  exact_match: effect size d_z = -0.474
  token_f1: effect size d_z = -0.474

  warnings:
    - metric 'exact_match': only 10 paired examples; bootstrap intervals are unreliable below 30
    - metric 'token_f1': only 10 paired examples; bootstrap intervals are unreliable below 30
    - 2 metrics compared, each at 95% confidence: if nothing really changed, the chance that at least one interval excludes 0 by noise alone is about 9.8% (if metrics were independent; up to 10.0% otherwise). Decide on one primary metric in advance.
```

প্রতিটি metric-এর জন্য `n` column দুটি run-এই score পাওয়া example গোনে। "CI includes 0" মানে মাত্র 10টি example দিয়ে এই পতনকে 95% confidence-এ noise থেকে আলাদা করা যায় না। আসল সিদ্ধান্তের জন্য আরও বেশি example ব্যবহার করুন। Warning-গুলোও একই কথা বলে, আর মনে করিয়ে দেয় দুটি metric একসঙ্গে দেখলে ভুল alarm-এর সম্ভাবনা বাড়ে। দেখুন [statistics](../../statistics.md)।

CI-এর মতো gate করুন:

```bash
osel check --baseline baseline.json --current current.json
echo $?    # 1 = regression detected
# PowerShell: Write-Output $LASTEXITCODE
osel check --baseline baseline.json --current current.json --tolerance 0.25
echo $?    # 0 = within tolerance
# PowerShell: Write-Output $LASTEXITCODE
```

bash ও zsh-এ `$?`-তে exit code থাকে। PowerShell-এ `$?` হলো `True` বা `False`, তাই comment-এ দেখানো মতো `$LASTEXITCODE` পড়ুন।

Default অবস্থায় `osel check` mean-এর *যেকোনো* পতনেই fail করে, noise-এর ভেতরে থাকলেও। শুধু paired interval-ও 0 বাদ দিলে fail করাতে `--require-ci` যোগ করুন। এই 10-example dataset-এ তা pass করে, কারণ পতনটিকে noise থেকে আলাদা করা যায় না:

```bash
osel check --baseline baseline.json --current current.json --require-ci
echo $?    # 0
# PowerShell: Write-Output $LASTEXITCODE
```

## নিজের data ব্যবহার করুন

নিজের script থেকে প্রতি প্রশ্নের score ইতিমধ্যে আছে? Dataset ও config বাদ দিতে পারেন: দেখুন
[Compare two files of scores](../../compare-scores.md)। osel-কে দিয়ে scoring করাতে:

1. একটি JSONL dataset লিখুন: প্রতি line-এ `{"id": "...", "input": ..., "reference": ...}` ([schema](../../dataset-schema.md))।
2. `{"id": "...", "output": ...}` আকারে প্রতি line-এ prediction তৈরি করুন, **অথবা** `system:` দিয়ে একটি Python function দেখিয়ে দিন ([config](../../config.md))।
3. `osel eval run your-config.yaml`।

## কাজ করেছে?

30 সেকেন্ডে জানান [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml)
check-in দিয়ে। osel-এর কোনো telemetry নেই, তাই এটি কাজে লেগেছে কিনা জানার একমাত্র উপায় এটাই। এটি ঐচ্ছিক ও public।
