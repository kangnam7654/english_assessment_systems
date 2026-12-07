# Hybrid Answer Reuse

[한국어](README.md)

A retrieval module that reuses an earlier answer when a similar question has already been answered, and sends only new questions to the LLM.
At Creverse I cut LLM calls by mixing BM25 with vector search; this rebuilds that idea on public data. No company code or data is included.

## Run

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

No API key is needed. The LLM slot holds a mock that only counts calls.

## Results

Share of questions sent to the LLM on the CLINC150 test split (4,399 questions), with reuse precision held at 90%.

| Method | LLM calls |
|---|---|
| BM25 only | 60.0% |
| Vector only | 21.2% |
| Hybrid RRF | 74.7% |
| Hybrid weighted sum | 20.2% |

Vector search alone came out almost the same; the hybrid was ahead by about 1 point.
RRF picked the right top candidate most often (89.0%), but its score only carries rank, so a threshold had nothing to work with.

BM25 is divided by the most the query could score and then added to the cosine. Min-max over the candidates always gives the top hit a 1, so nothing gets filtered.
Stopwords stay in. Learners often ask about a/an or in/on/at.

I also ran it on ELL Stack Exchange, and no method reached 90% precision there.
Data splits, confidence intervals and the commands to reproduce are in [docs/EXPERIMENT.en.md](docs/EXPERIMENT.en.md).

Data licenses: CLINC150 is CC BY 3.0 and ELL Stack Exchange posts are CC BY-SA; details are under [Data and licenses](docs/EXPERIMENT.en.md#data-and-licenses).
