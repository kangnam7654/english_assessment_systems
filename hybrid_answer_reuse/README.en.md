# Hybrid Answer Reuse

[한국어](README.md) · [Quick Start](#quick-start) · [Results](#results) · [Repository layout](../docs/repository_structure.md)

## About

**When an incoming question is close enough to one already answered, return the stored answer; send only the rest to the LLM.**

This module reconstructs work at Creverse that combined BM25 with vector search to reduce LLM calls.
The models, search corpus and settings used there are not carried over; everything here uses public data and code written for this repository.
All numbers below were measured with this module and are separate from the internal company evaluation cited in the portfolio.

## Quick Start

Install [uv](https://docs.astral.sh/uv/) and run from the **monorepo root**.
The default LLM is a mock that only counts calls, so no API key is needed.

```sh
uv sync --locked
uv run --locked answer-reuse-demo
```

The first run downloads the embedding model (all-MiniLM-L6-v2, about 90 MB) from Hugging Face.
Five English-learner questions and answers are stored up front, then six questions arrive in turn.

```text
[cache] score=0.581  Should I write 'a hour' or 'an hour'?
[cache] score=0.495  present perfect: 'since' or 'for' before a year?
[llm  ] score=0.098  How do I pronounce the word 'colonel'?
[cache] score=0.556  What's the meaning of 'break the ice'?
[cache] score=0.582  how is 'colonel' pronounced
[llm  ] score=0.112  Is 'irregardless' a real word?
LLM calls: 2 of 6 questions
```

The fifth question reuses the answer the LLM gave to the third one, which was stored on the way.
Threshold 0.4 and α=0.5 are demo values; the values chosen in the evaluation are listed under [Results](#results).

Without network access to the model, add `--embedder hashing`. Its vectors are word hashes, so it rarely finds
paraphrases; tests and CI use it to exercise the code path only.

A real model is reached through any OpenAI-compatible Chat Completions server.
The defaults point to a local Ollama address (`http://localhost:11434/v1`) and `gpt-oss:20b`.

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

| Path | Contents |
|---|---|
| `src/answer_reuse/search/` | BM25, vector search, weighted and RRF fusion, embedding wrappers |
| `src/answer_reuse/reuse/` | `AnswerReuseService`, which decides on reuse and stores new answers |
| `src/answer_reuse/llm/` | OpenAI-compatible client and mock |
| `src/answer_reuse/data/` | Converts CLINC150 and a Stack Exchange dump into evaluation JSONL |
| `src/answer_reuse/evaluation/` | Threshold search, bootstrap intervals, table and SVG chart |
| `src/answer_reuse/cli/` | `answer-reuse-download`, `-prepare`, `-evaluate`, `-report`, `-demo` |
| `docs/results/` | Result JSON (aggregate numbers only, no dataset text) |

## Design Decisions

**Scaling BM25 to 0–1.** Raw BM25 has no upper bound, so it cannot be added to a cosine similarity as is.
The score is divided by the most the query could earn, the sum of `idf·(k1+1)` over its distinct terms.
Per-query min-max scaling over the candidates was ruled out because it gives every query's top hit a score of 1,
which leaves nothing for a threshold to filter.

**Stopwords are kept.** Learners often ask about function words themselves, such as a/an or in/on/at.

**RRF fuses rankings well but makes a weak reuse gate.** An RRF score reflects rank alone and says nothing about how
close the match is. On the CLINC150 test split RRF had the highest top-1 accuracy (89.0%), yet holding reuse precision
at 0.90 required sending 74.7% of questions to the LLM. The weighted sum keeps the size of the cosine score.

"The same quality" is defined as **reuse precision at or above a target (0.90 or 0.95)**.
On the dev split the lowest threshold meeting the target with at least five reuses is chosen, then applied unchanged to test.
For each target, the weighted-sum α is also chosen on dev from 0.1–0.9 by fewest LLM calls; ties go to the value nearest 0.5.

A reuse counts as correct when the closest stored question belongs to the same group as the incoming one:
the same intent in CLINC150, or the same cluster of duplicate links on Stack Exchange.

## Measurement

| Item | CLINC150 (main) | ELL Stack Exchange (secondary) |
|---|---|---|
| Content | Virtual-assistant queries over 150 intents, plus out-of-scope queries | Questions from the English Language Learners Q&A site |
| Stored questions | 15,000 train queries (100 per intent) | 68,596 answered questions created before 2020-01-01 |
| Incoming questions | 7,500 val and test queries + 1,200 out-of-scope | 844 later questions marked as duplicates + 844 that are not |
| Dev / test | 4,301 / 4,399 | 853 / 835 |
| No correct stored answer | Out-of-scope queries | Non-duplicates |

- Embeddings: `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
- BM25 uses k1=1.2 and b=0.75; RRF uses k=60 over the top 100 of each retriever.
- Dev and test are split by a SHA-256 hash of the question ID (seed 13).
- One run on Apple M4 with MPS and Python 3.13.15. Scoring and threshold selection involve no randomness.
  Embedding took about 5 s for CLINC150 and about 100 s for ELL.
- 95% intervals come from a bootstrap over test questions (2,000 resamples, seed 0).
- No LLM is called during evaluation; the questions that would go to it are counted.

To reproduce (from the monorepo root):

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
| 0.90 | **Hybrid weighted, α=0.5** | 0.377 | **889 (20.2%)** [19.0, 21.3] | 89.0% | 82.9% | 12.0% |
| 0.95 | BM25 only | 0.437 | 3,955 (89.9%) [89.1, 90.8] | 93.5% | 11.0% | 0.0% |
| 0.95 | Vector only | 0.742 | 1,757 (39.9%) [38.6, 41.4] | 94.9% | 66.6% | 1.4% |
| 0.95 | Hybrid RRF | missed target on dev | 4,399 (100%) | – | – | – |
| 0.95 | **Hybrid weighted, α=0.8** | 0.626 | **1,684 (38.3%)** [36.9, 39.7] | 94.8% | 68.3% | 1.9% |

![LLM call rate against reuse precision on the CLINC150 test split. The weighted hybrid and vector-only curves nearly overlap; BM25 and RRF need more calls for the same precision.](docs/assets/clinc150-calls-vs-precision.en.svg)

Paired bootstrap differences on the same test questions (weighted hybrid minus the other method, percentage points):

| Target | Compared with | LLM call rate [95% CI] | Reuse precision [95% CI] |
|---|---|---|---|
| 0.90 | Vector only | −0.98 [−1.61, −0.27] | +0.48 [−0.32, +1.25] |
| 0.95 | Vector only | −1.66 [−2.11, −1.23] | −0.12 [−0.53, +0.26] |
| 0.90 | BM25 only | −39.80 [−41.28, −38.37] | −1.70 [−3.17, −0.31] |
| 0.95 | BM25 only | −51.63 [−53.03, −50.22] | +1.34 [−0.97, +3.71] |

Against vector search alone, the weighted hybrid cut LLM calls from 932 to 889 at the 0.90 target and from 1,757 to 1,684 at 0.95.
The reduction is small, 1–2 points, and the precision difference intervals include zero.
Against BM25 alone the gap is 40–52 points.

At the 0.90 target, the dev-chosen thresholds landed slightly under target on test: 88.5% for vector and 89.0% for the hybrid.
The absolute call rate depends on the data. CLINC150 stores 100 questions per intent, which gives many reuse opportunities;
a different question mix would give a very different rate. What carries over is the difference between methods.

### ELL Stack Exchange (secondary)

This data is closer to English-learning questions, but no method reached 0.90 reuse precision on dev,
so every method sent all questions to the LLM. The best test precision among points with 30 or more reuses was 38.7%, from vector search.

| Method | Top-1 accuracy on duplicates (test) |
|---|---|
| BM25 only | 4.9% |
| Vector only | 17.1% |
| Hybrid RRF | 10.7% |
| Hybrid weighted, α=0.5 | 17.3% |

Duplicate links usually point to one canonical question, and the store holds many similar questions without a link.
When one of those ranks first, it counts as wrong. No ranking of methods is drawn from this data.
Full numbers are in [docs/results/ell.json](docs/results/ell.json).

## Limitations

- The training data of all-MiniLM-L6-v2 includes Stack Exchange duplicate-question pairs, so the ELL result may be contaminated.
  CLINC150 is not in the model card's training list.
- CLINC150 is virtual-assistant traffic, not English-learning data. Its stored answers are per-intent placeholders,
  and a reuse is judged only on whether the intent matched.
- The quality of LLM-generated answers is not evaluated.
- One embedding model, one dataset where the method worked, one run.
- `AnswerReuseService` rebuilds the search index every time it stores an answer. It is sized for the demo.

## Tests

```sh
uv run --locked --package hybrid-answer-reuse pytest hybrid_answer_reuse -q
```

Small synthetic data and hashing embeddings cover search, the service, metrics, data conversion and the LLM client.
GitHub Actions (`.github/workflows/ci.yml`) runs the same tests and the hashing-embedder demo.

## Data and Licenses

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
