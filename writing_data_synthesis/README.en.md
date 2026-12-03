# Writing Data Synthesis

[한국어](README.md) | [Quick start](#quick-start) | [Grade rubrics](criteria/README.en.md) | [Repository layout](../docs/repository_structure.md)

## Overview

You ask for a grade and a genre, and this writes an English essay to match and then assesses it against that grade's rubric.

It is a portfolio rebuild of writing data generation work I did at Creverse, with no company code or private student data.
The whole generate, assess and store loop can run on fixed Mock responses.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and run from the monorepo root.
No model server is needed. The command takes one grade-6 argumentative request through generation and
assessment, reads the result back and reopens SQLite.

```sh
uv sync --locked
uv run --locked writing-mock-smoke \
  --data-dir .local-data/writing-data-synthesis/readme-demo
```

The input is a fictional school-garden assignment and passage with the grade-6 argumentative rubric.
It prints `execution_mode: mock`, a run ID, a result JSON path and a SQLite path.
Along the way it sends `POST /run`, goes through Mock generation and Mock assessment, saves to SQLite and reads the run back with `GET /runs/{id}`.
Mock essays and ratings say nothing about educational quality or whether the output would work as a real dataset.

## Flow

```mermaid
flowchart LR
    A[Grade · genre · assignment] --> B[Select grade rubric]
    B --> C{Mode}
    C -->|Generate| D[Generator]
    C -->|Assess existing text| E[Submitted essay]
    D --> F[Assessor]
    E --> F
    F --> G[Validate scores · calculate display values]
    G --> H[Save result · run state]
```

The requested genre's rubric comes from one of 13 grade files, kindergarten through grade 12.
Generation and assessment go through an OpenAI-compatible SDK adapter or a Mock that needs no network.
Model responses are validated with Pydantic, and the display values are calculated in code.
FastAPI requests and per-stage snapshots are stored in SQLite, and there is a local Next.js UI.

### Grade rubrics

The thirteen grade files hold 39 grade-and-genre combinations.
A grade-6 argumentative request, for example, loads the argumentative rubric from the grade-6 file.
K–5 support opinion, informative and narrative writing; grades 6–12 support argumentative,
informative and narrative writing.
[Browse grade rubrics](criteria/README.en.md) | [Sources and reconstruction](docs/rubric-evidence/README.en.md)

Content, organization, expression and conventions each get a 1–4 rating.
Source use is rated only when the assignment calls for it.
Code maps each rating to a 0–100 display value. These are not a total score,
and they are not meant for comparing ability across grades.

### What the generator and assessor see

The generator gets the assignment, the chosen grade and genre rubric, a target level and any required passages, but no existing essay.
The assessor gets the same assignment and rubric, the finished essay and the passages, but not the target level given to the generator.

Assessment-only requests skip the generator and assess the submitted essay.
The returned scores and status are checked, and a snapshot is saved at each stage of the run.

## How to run

### Prerequisites

You need Python 3.13 and [uv](https://docs.astral.sh/uv/); run `uv sync --locked` from the root.
The local UI also needs Node.js and npm, and a live model needs an OpenAI-compatible Chat Completions server with a model to call.

### Server

From the monorepo root, install the UI dependencies and start the Mock API and UI together:

```sh
npm ci --prefix writing_data_synthesis/frontend
uv run --locked writing-ui
```

Open [localhost:18742](http://127.0.0.1:18742) and fill in the fictional example.
The API runs on port 18741, and Ctrl+C stops both.
If those ports are taken, use `--api-port` and `--ui-port`.
This launcher always runs in Mock mode.

### API

| Endpoint | Result |
|---|---|
| `POST /run` | Generate and assess, or assess a supplied essay |
| `GET /runs/{run_id}` | Retrieve saved writing, assessment and run state |
| `GET /criteria?family=project` | List the 39 grade/genre selections |
| `GET /runtime` | Identify Mock or live model mode |

A demo request sets `rubric_id: "project-writing-v1"`, a grade such as `us_6`,
a supported `genre`, and the assignment in `user_prompt`.
Generation also takes `level`; assessment-only requests take `essay`.
Argumentative tasks need `source_passages`.

<details>
<summary>Live model configuration</summary>

To run the API directly, set `WDS_LLM_MODE=openai` and the server's
`WDS_LLM_BASE_URL`, `WDS_LLM_MODEL` and `WDS_LLM_API_KEY`.
The default base URL is `http://localhost:11434/v1`.
The adapter uses the OpenAI SDK's text Chat Completions format and ignores any
`OPENAI_API_KEY` and `OPENAI_BASE_URL` in the environment.
The `writing-ui` launcher picks Mock even when live model settings are present.

I haven't checked writing quality or assessment reliability with a live model here.
SQLite keeps interrupted runs, but they are not resumed automatically.

</details>

## Explore the code

Python code lives in [`src/writing_synthesis`](src/writing_synthesis).
The run sequence is in [`workflows/`](src/writing_synthesis/workflows), writing and assessment in [`agents/`](src/writing_synthesis/agents),
and grade routing in [`criteria/`](src/writing_synthesis/criteria).
The model adapter and Mock are in [`llm/`](src/writing_synthesis/llm), the API and persistence in [`api/`](src/writing_synthesis/api) and [`storage/`](src/writing_synthesis/storage),
and request and assessment schemas in [`schemas/`](src/writing_synthesis/schemas).

Executable rubrics are in [`criteria/grades/`](criteria/grades);
the readable rubrics and their sources start at the [rubric guide](criteria/README.en.md).

## Checks

From the monorepo root:

```sh
uv run --locked python -m unittest discover -s writing_data_synthesis/tests -t writing_data_synthesis -q
uv run --locked writing-materialize-rubrics --check
```

The tests cover grade/genre routing, score contracts, keeping generator and assessor inputs apart,
failure records and reading runs back after they are saved.
Right now the workflow does one generation-and-assessment pass or assesses a supplied essay.
Acceptance, regeneration and batch dataset export are not built yet.

[← Back to the monorepo](../README.en.md)
