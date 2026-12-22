# OSEL em português (Brasil)

!!! warning "Tradução da comunidade — assistida por máquina, aguardando revisão de um falante nativo; a versão em inglês é a oficial"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    Página inicial em inglês: [Home](../index.md) · Como ajudar a revisar: [Translations](../translations.md)

O osel é uma ferramenta de avaliação (evaluation) reprodutível e local-first: roda avaliações, salva um run record e compara duas execuções com intervalos de confiança pareados (paired confidence intervals).

## Páginas traduzidas

- [Início rápido (Quick start)](quickstart.md)
- [Ensino: notebook para sala de aula (Teaching)](teaching.md)
- [Notebook da aula (Jupyter, texto em português)](https://github.com/orridian/osel/blob/main/examples/notebooks/pt-BR/is-my-model-really-better.ipynb)

## Início rápido do README

Requer Python 3.10+. `pip install osel` instala a ferramenta; para rodar o exemplo incluído, clone o repositório:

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

Os resultados esperados estão documentados em [examples/quickstart/README.md](https://github.com/orridian/osel/blob/main/examples/quickstart/README.md) e são verificados no CI.

Exit codes: `0` ok · `1` regressão detectada · `2` entrada inválida · `3` erro interno.

Funcionou? Conte para nós em 30 segundos com o check-in [I ran osel](https://github.com/orridian/osel/issues/new?template=i_ran_osel.yml). O osel não tem telemetria, então esta é a única forma de sabermos. Usa em um projeto? Veja [ADOPTERS.md](https://github.com/orridian/osel/blob/main/ADOPTERS.md).
