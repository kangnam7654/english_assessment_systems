# English Assessment Systems

[한국어](README.md)

This repository rebuilds four pieces of work I did at Creverse with public data and new code. No company code, internal data or trained weights are included.
Every number here comes from experiments run fresh for this repository.

## Projects

### [Presentation Attitude Assessment](presentation_attitude_assessment/README.en.md)

Rates presentation attitude over a whole video from face and hand landmarks.
Built with FFmpeg, MediaPipe, a PyTorch GRU and FastAPI; training and evaluation run on synthetic coordinates without any video.

### [Writing Data Synthesis](writing_data_synthesis/README.en.md)

Given a grade and a genre, writes an English essay and assesses it against that grade's rubric.
It has 39 rubric combinations from kindergarten through grade 12 and runs on a Mock without a model server.

### [Child Speech Recognition](child_speech_recognition/README.en.md)

Parakeet TDT fine-tuned with NVIDIA NeMo for Korean children's English speech.
On a fixed Test split built from AI Hub audio, WER went from 14.45% to 8.50%. The audio and reference files are not redistributed.

### [Hybrid Answer Reuse](hybrid_answer_reuse/README.en.md)

Reuses an earlier answer when a similar question has already been answered, and sends only new questions to the LLM.
Closeness mixes BM25 with embedding scores, and the public CLINC150 data is used to compare LLM call rates across retrieval methods.

## Run

Install [uv](https://docs.astral.sh/uv/) and prepare the shared environment from the repository root:

```sh
uv sync --locked
```

The presentation, writing and answer-reuse modules share Python 3.13 and `uv.lock`; each README's Run section has a command to try.
Only child ASR training uses a separate CUDA environment.
[Shared Python environment](docs/python_environment.md) | [Repository layout](docs/repository_structure.md)

[MIT License](LICENSE). Third-party data and media retain their original terms.
