# Ensino: "Meu modelo é mesmo melhor?"

!!! warning "Tradução da comunidade — assistida por máquina, aguardando revisão de um falante nativo; a versão em inglês é a oficial"
    Community translation — machine-assisted, awaiting review by a native speaker; the English version is authoritative.
    Original em inglês: [Teaching](../teaching.md) · Como ajudar a revisar: [Translations](../translations.md)

Um notebook de aula gratuito e autocontido, de 45 minutos, para disciplinas universitárias de ML/NLP. Roda no Colab ou em qualquer instalação Jupyter, precisa só da biblioteca padrão do Python e do `osel` (matplotlib é opcional), e toda simulação tem seed fixa, então a turma inteira vê os mesmos números.

[Abrir no Colab (versão em português)](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/pt-BR/is-my-model-really-better.ipynb)
· [Ver no GitHub](https://github.com/orridian/osel/blob/main/examples/notebooks/pt-BR/is-my-model-really-better.ipynb)
· [Original em inglês](https://colab.research.google.com/github/orridian/osel/blob/main/examples/notebooks/is-my-model-really-better.ipynb)

O padrão do link do Colab é
`https://colab.research.google.com/github/orridian/osel/blob/main/<path-to-notebook>`; troque
`main` por uma tag (por exemplo `v0.1.0a5`) para fixar a versão durante um semestre.

## Objetivos de aprendizagem

Ao final, os alunos conseguem:

1. Explicar por que intervalos de confiança sobrepostos de cada modelo não mostram que os dois modelos são iguais.
2. Rodar e interpretar um teste exato de McNemar (exact McNemar test) e um intervalo pareado (paired interval) para a diferença de acurácia.
3. Usar as questões que "viraram" (discordantes, discordant) para julgar a força de uma diferença.
4. Estimar por simulação com que frequência um benchmark de dado tamanho detecta uma diferença real (poder estatístico, power).
5. Corrigir para várias comparações com o procedimento de Holm.
6. Enunciar as suposições por trás desses métodos e quando elas falham.

## Tempo sugerido (45 minutos)

| Seção | Minutos |
|---|---|
| 1. Dois modelos, 72% vs 69% | 5 |
| 2. Não pareado vs pareado | 8 |
| 3. McNemar exato e intervalo pareado | 10 |
| 4. Questões que viraram | 5 |
| 5. Benchmarks pequenos e poder | 8 |
| 6. Várias métricas e Holm | 5 |
| 8. Suposições | 4 |
| 7. Exercícios | tarefa de casa ou laboratório |

## Notas para professores

- O notebook inteiro executa em poucos segundos; a primeira célula instala o `osel` pelo PyPI.
- As soluções dos exercícios estão em células de código recolhidas logo abaixo de cada exercício.
- Pré-requisitos: distribuição binomial e a ideia de intervalo de confiança.
- A seção 5 é a que mais rende discussão: num benchmark do tamanho do HumanEval (164 problemas), uma melhoria real de 5 pontos só é detectada cerca de um quarto das vezes.
- Para uma sessão prática mais longa (meetups, bootcamps, workshops em empresas), veja o kit de 90 minutos do [Workshop](../workshop.md): slides, três notebooks de exercícios com soluções e um guia do facilitador (em inglês).
- Para ir além com execuções reais, veja [Compare two lm-evaluation-harness runs](../howto-lm-eval.md) e [Comparing runs & statistics](../statistics.md) (em inglês).
