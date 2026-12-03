# Child Speech Recognition

[한국어](README.md) | [Results](#results) | [Experiment record](docs/EXPERIMENTS.md) | [Repository layout](../docs/repository_structure.md)

## Overview

I fine-tuned Parakeet to transcribe Korean children's English speech more accurately.

This rebuilds children's English transcription work I did at Creverse as a new experiment on AI Hub data, so the numbers below are not from the company system, and no company code, internal data or weights are included.

## Quick start

You can look at the published metrics without setting up the training environment.
Run this from the monorepo root:

```sh
python3 -m json.tool child_speech_recognition/results/test.json
```

`before.wer` of 0.14448 is 14.45%, and `after.wer` of 0.08497 is 8.50%.
Audio and trained model weights are not in the repository.

## Flow

```mermaid
flowchart LR
    A[AI Hub audio and source labels] --> B[Review and curate labels]
    B --> C[Speaker-group split]
    C --> D[NeMo Parakeet training]
    D --> E[Select on Validation]
    E --> F[Compare on fixed Test]
```

Labels in the AI Hub 541 free-speech subset were checked for typos and unclear markers, and some recordings were compared with local Whisper transcripts.
The audio was then split by speaker group, and Parakeet TDT 0.6B v2 was trained with NVIDIA NeMo, an explicit PyTorch loop and AdamW.
Validation WER was measured every 0.25 epoch to keep the lowest checkpoint, and WER and CER before and after training were compared on identical Test audio, references and text normalization.

### Label review

If a transcript is wrong, the model learns the wrong target. Before training,
we checked the source labels for typos and unclear markers such as `NNN`. We also
compared some recordings with local Whisper transcripts, but a disagreement alone
wasn't enough to change a label. Uncertain text stayed as it was, and recordings
marked `NNN` were excluded.

These rules are in the [`asr-review-labels` command](src/child_speech/cli/review_labels.py).
`queue` lists labels to revisit, and `apply` uses only changes a reviewer approved. The source ZIP stays untouched.

With fictional examples: `I can spel.` gets `spel` corrected to `spell` if the typo is confirmed, and `NNN sees a rose.` is excluded because the missing words can't be recovered.
`I saw a tree.` keeps its source text even if Whisper writes `I see a tree.`

The [review guide](docs/EXPERIMENTS.md#label-review) covers the command and approval
file format. It is also available [in Korean](docs/LABEL_REVIEW.md).

### Data and model

The source is the free-speech portion of the official Validation set in
[AI Hub's children's English speech dataset](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541).
The Train/Validation/Test sets below are our own repartition, not the provider's
official evaluation splits.

| Split | Utterances | Duration | Purpose |
|---|---:|---:|---|
| Train | 41,183 | 58.87 hours | Fine-tune the model |
| Validation | 5,178 | 7.16 hours | Select a checkpoint during training |
| Test | 4,567 | 7.41 hours | Compare the selected model with the baseline |

The 2.75-epoch checkpoint had the lowest Validation WER of the three-epoch run, at 10.78%.
Test was used only after that checkpoint was chosen; picking it by Test score would make the
final result look better than it is. The target of under 10% Validation WER was not reached.
The [experiment record](docs/EXPERIMENTS.md) has the full setup.

## Results

WER went from 14.45% to 8.50% on the same 4,567 Test recordings.

![Results overview of the new AI Hub experiment. Test WER on the same 4,567 Test recordings: 14.45% before fine-tuning, 8.50% after. Two published model outputs: improved "Grandpa's house is in Soul." to "Grandpa's house is in Seoul" (word errors 1 → 0) and regressed "And Grandpa read me a book." to "And grandpa reads me a book" (word errors 0 → 1). Illustrative examples, not a random sample.](docs/assets/asr-results-overview.svg)

The graphic is generated only from the public [Test metrics](results/test.json)
and [transcript examples](results/examples.json).

| Metric | Before fine-tuning | After fine-tuning |
|---|---:|---:|
| Word error rate ↓ | 14.45% | 8.50% |
| Character error rate ↓ | 8.14% | 4.54% |

WER counts substitutions, deletions and insertions against the reference words.
Word errors went down by 41.2% in relative terms.
[Exact metrics](results/test.json) | [Validation record](results/validation.json)

### Transcript examples

| Before | After | Word errors before | Word errors after |
|---|---|---:|---:|
| Grandpa's house is in Soul. | Grandpa's house is in Seoul | 1 | 0 |
| And Grandpa read me a book. | And grandpa reads me a book | 0 | 1 |

These are one improvement and one regression, picked to show what the outputs look like.
They are not a random sample; use the Test WER above for overall performance.
The references are the labels that ship with the dataset. [More examples and how they were picked](results/examples.json)

This is not an official AI Hub benchmark score. The same Test data had been seen
in earlier experiments, so it is not a fresh external holdout either. Speakers were separated
by metadata; we did not check that each one is really a different person.

## How to run

### Prerequisites

Training needs a separate Linux/CUDA and NeMo environment and authorized AI Hub audio.
NeMo is not part of the shared application environment.
Follow the [environment and fixed-split setup](docs/EXPERIMENTS.md#run-the-code) first.

### Data preparation

1. Get authorized access to the [AI Hub dataset](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541).
   Put the official Validation free-speech labels `VL_eng_free_01.zip` and audio
   `VS_eng_free_01.zip` in `.local-data/aihub541/`.
2. [Review labels](docs/EXPERIMENTS.md#label-review) and apply only approved changes.
   The command writes `eligible.jsonl` and `excluded.jsonl`; it does not create
   Train/Validation/Test manifests.
3. Training needs speaker-group-separated `splits/{train,validation,test}.jsonl`.
   The recorded experiment checked metadata groups and duplicate audio hashes,
   then repartitioned at roughly 80:10:10. Its approvals and fixed manifests are
   private. The public review command does not generate these splits, so a new
   split is a separate experiment and may give different metrics.

### Train and test

Run these on the CUDA host, from the repository root, once the environment and data are ready.
`ASR_DATA_DIR` must hold the source audio ZIP and the recorded
`splits/{train,validation,test}.jsonl` files. Pick a new output directory for the experiment.

```sh
export ASR_DATA_DIR="$PWD/.local-data/aihub541"
export ASR_RUN_DIR="$PWD/.local-data/asr-nemo-reproduction"
.local-data/asr-nemo-venv/bin/python -m child_speech.cli.train
.local-data/asr-nemo-venv/bin/python -m child_speech.cli.evaluate_test
```

Run the second command only after the Validation checkpoint has been selected.
The data, split manifests and checkpoint are not public, so the repository alone can't
reproduce the reported training result.

<details>
<summary>Build local listening examples with authorized audio</summary>

Prepare the paired prediction files, then run:

```sh
uv pip install --python .venv/bin/python --no-deps -e child_speech_recognition
.venv/bin/python -m child_speech.cli.build_examples \
  --before .local-data/asr-nemo/test-0.jsonl \
  --after .local-data/asr-nemo/test-28314.jsonl \
  --audio-zip .local-data/aihub541/VS_eng_free_01.zip \
  --private-output .local-data/asr-listening \
  --public-output child_speech_recognition/results/examples.json
```

Open `.local-data/asr-listening/index.html` locally.
The HTML embeds the source audio, so keep it private.

</details>

## Explore the code

Python code lives in [`src/child_speech`](src/child_speech).
Audio and model loading are in [`common/`](src/child_speech/common), label candidates and approvals in [`data/`](src/child_speech/data),
fine-tuning in [`training/`](src/child_speech/training) and the fixed Test evaluation in [`evaluation/`](src/child_speech/evaluation).
[`reporting/`](src/child_speech/reporting) builds the before/after comparison, the results graphic and the local listening page, and [`cli/`](src/child_speech/cli) holds the commands.

Public aggregate metrics are in [`results/`](results); experiment details are in
[`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md).

## Checks

From the repository root, this checks the public results and example handling without ML dependencies:

```sh
PYTHONPATH=child_speech_recognition/src python3 -m unittest discover -s child_speech_recognition/tests -v
```

This checks that the results graphic matches the public JSON; drop `--check` to regenerate it:

```sh
PYTHONPATH=child_speech_recognition/src python3 -m child_speech.reporting.results_overview --check
```

Model source: [Parakeet model and license](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2)

[← Back to the monorepo](../README.en.md)
