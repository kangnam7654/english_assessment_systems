# Hybrid Answer Reuse

[한국어](README.md) | [Quick start](#quick-start) | [Results](#results) | [Repository layout](../docs/repository_structure.md)

## Overview

If a new question is close enough to one that has already been answered, the stored answer is returned; otherwise the question goes to the LLM.
Closeness is a mix of a BM25 score and the cosine similarity of sentence embeddings.

This rebuilds work I did at Creverse, combining BM25 with vector search to cut LLM calls, using only public data and new code; every number here was measured with this module.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and run from the monorepo root.
The default LLM is a mock that only counts calls, so you don't need an API key.

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

The first run downloads all-MiniLM-L6-v2 (about 90 MB) from Hugging Face.
The demo stores five English-learner questions with answers, then sends six questions one at a time.

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

The LLM answered the third question, and that answer was stored and reused for the fifth.
Threshold 0.4 and α=0.5 are just for the demo. The values picked in the evaluation are under [Results](#results).

If you can't download the model, add `--embedder hashing`. It builds vectors from word hashes, so it rarely
finds paraphrases. Tests and CI use it only to check that the code runs end to end.

Any OpenAI-compatible Chat Completions server works as the real LLM.
Unless you set otherwise, it points at a local Ollama address (`http://localhost:11434/v1`) and `gpt-oss:20b`.

```sh
export ANSWER_REUSE_LLM_BASE_URL=https://api.example.com/v1
export ANSWER_REUSE_LLM_API_KEY=...
export ANSWER_REUSE_LLM_MODEL=<model>
uv run --locked answer-reuse-demo --llm openai
```

`OPENAI_API_KEY` is ignored. For a non-local address the command stops if `ANSWER_REUSE_LLM_API_KEY` is unset.

## Structure

```mermaid
flowchart LR
    Q[Incoming question] --> B[BM25 score<br/>divided by the query's upper bound]
    Q --> V[MiniLM embedding<br/>cosine similarity]
    B --> H["Weighted sum α×cos + (1−α)×BM25"]
    V --> H
    H --> D{Score of the closest stored<br/>question ≥ threshold?}
    D -->|yes| C[Return the stored answer]
    D -->|no| L[Call the LLM]
    L --> S[Store the question and answer]
```

The code lives under `src/answer_reuse/`.

```text
search/       BM25, vector search, weighted and RRF fusion, embedding wrappers
reuse/        AnswerReuseService, which decides on reuse and stores new answers
llm/          OpenAI-compatible client and mock
data/         converts CLINC150 and a Stack Exchange dump into evaluation JSONL
evaluation/   threshold search, bootstrap intervals, table and SVG chart
cli/          answer-reuse-download, -prepare, -evaluate, -report, -demo
```

Result JSON files are in `docs/results/`.

## Design

Raw BM25 has no upper bound, so you can't add it to a cosine similarity as is.
I divide it by the most the query could score: the sum of `idf·(k1+1)` over its distinct terms.
I didn't use min-max scaling over the candidates. It gives every query's top hit a score of 1,
and then a threshold has nothing to filter.

Stopwords stay in. Learners often ask about function words themselves, like a/an or in/on/at.

There are two fusion methods, a weighted sum and RRF. An RRF score reflects rank only and says nothing about
how close the match is. On the CLINC150 test split RRF had the best top-1 accuracy (89.0%), yet holding reuse
precision at 0.90 meant sending 74.7% of questions to the LLM. The weighted sum keeps the size of the cosine score.

Keeping quality means keeping reuse precision at or above a target, 0.90 or 0.95.
On the dev split I pick the lowest threshold that meets the target with at least five reuses, then apply it unchanged to test.
The weighted-sum α is also picked on dev for each target, from 0.1–0.9, by fewest LLM calls; ties go to the value nearest 0.5.

A reuse is correct when the closest stored question is in the same group as the incoming one.
In CLINC150 that is the same intent; on Stack Exchange it is the same cluster of duplicate links.

## How to reproduce

The main experiment uses CLINC150: virtual-assistant queries over 150 intents, plus out-of-scope queries.
The 15,000 train queries (100 per intent) are stored, and the 7,500 val and test queries plus 1,200 out-of-scope ones
come in as new questions. Out-of-scope queries have no correct stored answer.

The secondary experiment uses ELL Stack Exchange, the English Language Learners Q&A site.
The store holds 68,596 answered questions created before 2020-01-01. Incoming are 844 later questions marked as
duplicates and 844 that are not; the non-duplicates have no correct stored answer.

Dev and test are split by a SHA-256 hash of the question ID (seed 13): 4,301 / 4,399 for CLINC150 and 853 / 835 for ELL.

Embeddings come from `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
BM25 uses k1=1.2 and b=0.75, and RRF uses k=60 over the top 100 of each retriever.
The 95% intervals come from a bootstrap over test questions (2,000 resamples, seed 0).
No LLM is called during evaluation; the questions that would go to it are counted.

Everything ran once on Apple M4 with MPS and Python 3.13.15. Scoring and threshold selection involve no randomness.
Embedding took about 5 s for CLINC150 and about 100 s for ELL.

From the monorepo root:

```sh
uv run --locked answer-reuse-download --dataset clinc150
uv run --locked answer-reuse-prepare --dataset clinc150
uv run --locked answer-reuse-evaluate --dataset clinc150 --device mps
uv run --locked answer-reuse-report .local-data/hybrid_answer_reuse/results/clinc150.json \
  --chart .local-data/hybrid_answer_reuse/results/clinc150.svg
```

`--dataset ell` downloads a 237 MB 7z archive. Both downloads are checked against a SHA-256 before extraction.
Without `--device`, sentence-transformers picks the device.

## Results

### CLINC150 test (4,399 questions)

| Target precision | Method | Threshold | LLM calls [95% CI] | Reuse precision | Answerable, reused correctly | Unanswerable, reused |
|---|---|---|---|---|---|---|
| 0.90 | BM25 only | 0.306 | 2,640 (60.0%) [58.6, 61.4] | 90.7% | 42.3% | 1.7% |
| 0.90 | Vector only | 0.614 | 932 (21.2%) [20.0, 22.4] | 88.5% | 81.4% | 11.3% |
| 0.90 | Hybrid RRF | 1.000 | 3,287 (74.7%) [73.4, 76.0] | 90.5% | 26.7% | 6.0% |
| 0.90 | Hybrid weighted, α=0.5 | 0.377 | 889 (20.2%) [19.0, 21.3] | 89.0% | 82.9% | 12.0% |
| 0.95 | BM25 only | 0.437 | 3,955 (89.9%) [89.1, 90.8] | 93.5% | 11.0% | 0.0% |
| 0.95 | Vector only | 0.742 | 1,757 (39.9%) [38.6, 41.4] | 94.9% | 66.6% | 1.4% |
| 0.95 | Hybrid RRF | missed target on dev | 4,399 (100%) | – | – | – |
| 0.95 | Hybrid weighted, α=0.8 | 0.626 | 1,684 (38.3%) [36.9, 39.7] | 94.8% | 68.3% | 1.9% |

![LLM call rate against reuse precision on the CLINC150 test split. The weighted hybrid and vector-only curves nearly overlap; BM25 and RRF need more calls for the same precision.](docs/assets/clinc150-calls-vs-precision.en.svg)

The next table gives paired bootstrap differences on the same test questions: weighted hybrid minus the other method, in percentage points.

| Target | Compared with | LLM call rate [95% CI] | Reuse precision [95% CI] |
|---|---|---|---|
| 0.90 | Vector only | −0.98 [−1.61, −0.27] | +0.48 [−0.32, +1.25] |
| 0.95 | Vector only | −1.66 [−2.11, −1.23] | −0.12 [−0.53, +0.26] |
| 0.90 | BM25 only | −39.80 [−41.28, −38.37] | −1.70 [−3.17, −0.31] |
| 0.95 | BM25 only | −51.63 [−53.03, −50.22] | +1.34 [−0.97, +3.71] |

Compared with vector search alone, the weighted hybrid cut LLM calls from 932 to 889 at the 0.90 target and from 1,757 to 1,684 at 0.95.
That is a small gain of 1–2 points, and the intervals for the precision difference include zero.
Against BM25 alone the gap is 40–52 points.

At the 0.90 target, the thresholds picked on dev came in slightly under target on test: 88.5% for vector and 89.0% for the hybrid.

The call rate itself depends heavily on the data. CLINC150 stores 100 questions per intent, which leaves a lot to reuse,
and a different mix of questions could give a very different rate. The difference between methods is the part worth carrying over.

### ELL Stack Exchange (secondary)

This data is closer to English-learning questions, but no method reached 0.90 reuse precision on dev,
so every method sent all questions to the LLM. Among test points with 30 or more reuses, the best precision was 38.7%, from vector search.

Top-1 accuracy on duplicates (test) was 4.9% for BM25 only, 17.1% for vector only, 10.7% for hybrid RRF and
17.3% for the weighted hybrid (α=0.5). Duplicate links usually point to one canonical question, and the store holds
many similar questions without a link. When one of those ranks first, it counts as wrong. I don't rank the methods on this data.
Full numbers are in [docs/results/ell.json](docs/results/ell.json).

## Limitations

The training data of all-MiniLM-L6-v2 includes Stack Exchange duplicate-question pairs, so the ELL result may be contaminated.
CLINC150 is not in the model card's training list.

CLINC150 is virtual-assistant traffic, not English-learning data. Its stored answers are per-intent placeholders,
so a reuse is judged only on whether the intent matched. The quality of LLM-generated answers is not evaluated.

These results come from one embedding model, one dataset where the method worked, and one run.
`AnswerReuseService` rebuilds the search index every time it stores an answer, which is fine at demo size.

## Tests

```sh
uv run --locked --package hybrid-answer-reuse pytest hybrid_answer_reuse -q
```

Small synthetic data and hashing embeddings cover search, the service, metrics, data conversion and the LLM client.
GitHub Actions (`.github/workflows/ci.yml`) runs the same tests and the hashing-embedder demo.

## Data and licenses

Data and model weights are not committed. Downloads go to the git-ignored `.local-data/hybrid_answer_reuse/`;
set `ANSWER_REUSE_DATA_DIR` to change it.

| Resource | Source | License |
|---|---|---|
| CLINC150 | [clinc/oos-eval](https://github.com/clinc/oos-eval) `data_full.json`, pinned to commit `828f809` | CC BY 3.0 |
| ELL Stack Exchange | [Stack Exchange Data Dump](https://archive.org/details/stackexchange) `ell.stackexchange.com.7z` (2024-04) | CC BY-SA 2.5/3.0/4.0, per post |
| all-MiniLM-L6-v2 | [Hugging Face](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 |
| py7zr (ELL extraction) | PyPI | LGPL-2.1-or-later |

CLINC150 citation: Stefan Larson et al. 2019. *An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction.* EMNLP-IJCNLP.
Stack Exchange posts are not redistributed; `docs/results/` holds aggregate numbers only.
