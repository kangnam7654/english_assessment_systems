# English Assessment Systems

[한국어](README.md) | [Projects](#projects) | [Quick start](#quick-start) | [Repository layout](docs/repository_structure.md)

## Overview

This repository collects four projects: presentation-video analysis, English writing data generation, child English ASR and answer-reuse search.

They rebuild work I did at Creverse as a portfolio; no company code, internal data or trained weights are included, and every number here comes from experiments run fresh for this portfolio.

Each project stands on its own. The presentation, writing and answer-reuse modules share
Python 3.13 and `uv.lock`, and child ASR training uses a separate CUDA environment.

## Projects

### [Presentation Attitude Assessment](presentation_attitude_assessment/README.en.md)

This rates presentation attitude over a whole video from face and hand landmarks.
FFmpeg reads the frames, and MediaPipe coordinates are normalized and smoothed before they go into a PyTorch GRU.
You'll find preprocessing visuals, a synthetic training and evaluation example, and a FastAPI upload demo.

### [Writing Data Synthesis](writing_data_synthesis/README.en.md)

Given a grade and a genre, this writes an English essay and assesses it against that grade's rubric.
It picks one of 39 rubric combinations from kindergarten through grade 12 and runs generation, assessment and storage as a Python workflow.
Models are reached through an OpenAI-compatible SDK, and the FastAPI service keeps results in SQLite. A Mock API and UI run without a model server.

### [Child Speech Recognition](child_speech_recognition/README.en.md)

I fine-tuned Parakeet TDT with NVIDIA NeMo for Korean children's English speech.
On a fixed Test split built from AI Hub audio, WER went from 14.45% to 8.50%.
Metrics and transcript examples are public; the audio and reference files are not redistributed.

[![Results overview of the new AI Hub experiment. Test WER on the same 4,567 Test recordings: 14.45% before fine-tuning, 8.50% after. One improved and one regressed transcript example, not a random sample.](child_speech_recognition/docs/assets/asr-results-overview.svg)](child_speech_recognition/README.en.md#results)

[Detailed results and caveats](child_speech_recognition/README.en.md#results)

### [Hybrid Answer Reuse](hybrid_answer_reuse/README.en.md)

When a question is close to one already answered, this returns the stored answer instead of calling the LLM. Closeness mixes BM25 with sentence-transformers embeddings.
On the public CLINC150 data, with thresholds set for a 0.90 reuse-precision target,
the LLM call rate was 60.0% for BM25 alone, 21.2% for vector alone and 20.2% for the hybrid.
The demo runs with a mock LLM and no API key; real models connect through an OpenAI-compatible SDK.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and prepare the shared environment from the repository root:

```sh
uv sync --locked
```

Each project README has an example you can run right away.

| Project | Start here | What you can inspect |
|---|---|---|
| Presentation attitude | [Quick start](presentation_attitude_assessment/README.en.md#quick-start) | Training and evaluation with synthetic coordinates |
| Writing data | [Quick start](writing_data_synthesis/README.en.md#quick-start) | Mock generation, assessment and SQLite storage |
| Child ASR | [Result and instructions](child_speech_recognition/README.en.md#quick-start) | Public fixed-Test metrics |
| Answer reuse | [Quick start](hybrid_answer_reuse/README.en.md#quick-start) | Reuse decisions and LLM call count with a mock LLM |

For CUDA training or anything that needs source data, follow the project's own guide.
[Shared Python environment](docs/python_environment.md) | [Repository layout](docs/repository_structure.md)

## Repository layout

```text
presentation_attitude_assessment/   video preprocessing, training and upload API
writing_data_synthesis/             grade rubrics, generation and assessment
child_speech_recognition/           child ASR experiments and public results
hybrid_answer_reuse/                BM25 and vector hybrid search, answer-reuse evaluation
docs/                               shared environment and folder conventions
```

[MIT License](LICENSE). Third-party data and media retain their original terms.
