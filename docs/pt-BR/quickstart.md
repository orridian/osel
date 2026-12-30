# Início rápido (Quick start)

!!! warning "Tradução da comunidade — assistida por máquina, aguardando revisão de um falante nativo; a versão em inglês é a oficial"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    Original em inglês: [Quick start](../quickstart.md) · Como ajudar a revisar: [Translations](../translations.md)

!!! danger "Configs podem executar código — só rode configs em que você confia"
    Uma config do osel pode apontar para uma função Python (`system:`) ou uma métrica customizada, e o osel **importa e executa esse código com as suas permissões**. O osel **não tem sandbox**. Rodar a config de outra pessoa é como rodar o script dela. Não rode configs de desconhecidos, e não rode configs não confiáveis em jobs de CI com acesso a secrets.

## Instalação

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install osel
osel --version
```

## Rode o exemplo

```bash
git clone https://github.com/orridian/osel.git
cd osel/examples/quickstart
osel dataset validate data.jsonl
```

```text
VALID: data.jsonl: 10 examples, identity sha256:d989320b...
```

Rode o baseline (modelo v1) e o candidato (modelo v2):

```bash
osel eval run config.yaml --output baseline.json
osel eval run config_v2.yaml --output current.json
```

Cada execução imprime uma tabela: média, intervalo de confiança (confidence interval), número de exemplos avaliados, número de erros e se maior ou menor é melhor. Cada execução também é salva em `.osel/runs/`.

Compare as duas:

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

A coluna `n` conta os exemplos avaliados nas duas execuções, para cada métrica. "CI includes 0" (o intervalo inclui 0) significa que, com só 10 exemplos, essa queda não pode ser distinguida de ruído com 95% de confiança. Use mais exemplos para decisões reais. Os avisos dizem o mesmo e lembram que checar duas métricas ao mesmo tempo torna um alarme falso mais provável. Veja [estatística (statistics)](../statistics.md).

Faça o gate como o CI faria:

```bash
osel check --baseline baseline.json --current current.json
echo $?    # 1 = regression detected
# PowerShell: Write-Output $LASTEXITCODE
osel check --baseline baseline.json --current current.json --tolerance 0.25
echo $?    # 0 = within tolerance
# PowerShell: Write-Output $LASTEXITCODE
```

No bash e no zsh, `$?` guarda o exit code. No PowerShell, `$?` é `True` ou `False`, então leia `$LASTEXITCODE`, como mostram os comentários.

Por padrão, `osel check` falha com *qualquer* queda na média, mesmo dentro do ruído. Para falhar só quando o intervalo pareado (paired interval) também exclui 0, adicione `--require-ci`. Neste dataset de 10 exemplos ele passa, porque a queda não se distingue de ruído:

```bash
osel check --baseline baseline.json --current current.json --require-ci
echo $?    # 0
# PowerShell: Write-Output $LASTEXITCODE
```

## Use seus próprios dados

1. Escreva um dataset JSONL: um `{"id": "...", "input": ..., "reference": ...}` por linha ([schema](../dataset-schema.md)).
2. Gere predições como `{"id": "...", "output": ...}` por linha, **ou** aponte `system:` para uma função Python ([config](../config.md)).
3. `osel eval run your-config.yaml`.

## Funcionou?

Conte para nós em 30 segundos com o check-in [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml). O osel não tem telemetria, então esta é a única forma de sabermos que ele ajudou alguém. É opcional e público.
