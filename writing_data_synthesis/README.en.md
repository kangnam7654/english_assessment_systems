# Writing Data Synthesis

[한국어](README.md)

Given a grade and a genre, this workflow writes an English essay, assesses it against that grade's rubric and keeps the result in SQLite.
It is a rebuild of writing data generation work I did at Creverse. No company code or private student data is included.

## Run

```sh
uv sync --locked
uv run --locked writing-mock-smoke \
  --data-dir .local-data/writing-data-synthesis/readme-demo
```

No model server is needed. The command takes one grade-6 argumentative request through generation and assessment, reads the result back and reopens SQLite.
It prints `execution_mode: mock`, a run ID, a result JSON path and a SQLite path.
Mock essays and ratings say nothing about educational quality or whether the output would work as a real dataset.

## Rubrics

Thirteen grade files, kindergarten through grade 12, hold 39 grade-and-genre combinations.

| Grades | Genres |
|---|---|
| K–5 | Opinion, informative, narrative |
| 6–12 | Argumentative, informative, narrative |

Content, organization, expression and conventions each get a 1–4 rating; source use is rated only when the assignment calls for it.
Code maps each rating to a 0–100 display value. These are not a total score, and they are not meant for comparing ability across grades.

The assessor gets the same assignment and rubric as the generator, but not the target level given to the generator.
Model responses are validated with Pydantic, and the display values are calculated in code.
A live model connects through an OpenAI-compatible SDK, but I haven't checked writing quality or assessment reliability with a live model here.
Right now the workflow does one generation-and-assessment pass or assesses a supplied essay. Acceptance, regeneration and batch dataset export are not built yet.

The flow, local UI and API, and live model settings are in [docs/DESIGN.en.md](docs/DESIGN.en.md); the grade rubrics are at [criteria/README.en.md](criteria/README.en.md).
The rubrics were reconstructed from UEN, Smarter Balanced and Oregon rubrics and CCSS; sources and terms of use are in [Sources and reconstruction](docs/rubric-evidence/README.en.md#originals-and-attribution).
