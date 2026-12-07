# Experiment record

[English overview](../README.en.md) · [한국어 개요](../README.md) · [한국어 실험 기록](EXPERIMENTS.ko.md) · [한국어 라벨 검수](LABEL_REVIEW.md)

This holds the full training record plus what was cut from the README: the flow, transcript examples, caveats, run steps and code layout.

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

## Data and selection

| Split | Utterances | Hours | Metadata speaker groups | Purpose |
|---|---:|---:|---:|---|
| Train | 41,183 | 58.87 | 84 | Fine-tune the model |
| Validation | 5,178 | 7.16 | 10 | Select a checkpoint during training |
| Test | 4,567 | 7.41 | 10 | Compare the selected model with the baseline |

The source is the free-speech portion of the official Validation set in
[AI Hub's children's English speech dataset](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541).
The 2.75-epoch checkpoint had the lowest Validation WER of the three-epoch run, at 10.78%.
Test was used only after that checkpoint was chosen; picking it by Test score would make the
final result look better than it is. The target of under 10% Validation WER was not reached.

Source: the downloaded **official Validation free-speech subset** of AI Hub 541,
repartitioned locally. This is not the provider's official Train/Test protocol.
84 recordings containing a standalone `NNN`-style marker were excluded. Only two
explicit typographical label corrections were approved; grammar and ambiguous
word choices were retained. Split construction used seed 20260911; training order
used seed 20260912. Audio hashes, conservative speaker groups and split disjointness
were checked. The historical review decisions and full split manifests remain private.

Training scripts require the exact prepared manifests, checked against
[recorded hashes](../results/protocol.json). This repository does not reconstruct the
entire historical manual-review process from a new download. The reusable review
command below implements the documented rules, but the approved decisions and
recorded split manifests are private.

## Label review

If a transcript is wrong, the model learns the wrong target. Before training,
we checked the source labels for typos and unclear markers such as `NNN`. We also
compared some recordings with local Whisper transcripts, but a disagreement alone
wasn't enough to change a label. Uncertain text stayed as it was, and recordings
marked `NNN` were excluded.

These rules are in the [`asr-review-labels` command](../src/child_speech/cli/review_labels.py).
`queue` lists labels to revisit, and `apply` uses only changes a reviewer approved. The source ZIP stays untouched.

With fictional examples: `I can spel.` gets `spel` corrected to `spell` if the typo is confirmed, and `NNN sees a rose.` is excluded because the missing words can't be recovered.
`I saw a tree.` keeps its source text even if Whisper writes `I see a tree.`
The review guide is also available [in Korean](LABEL_REVIEW.md).

Two obvious spelling/punctuation corrections were first approved from text
review; they were not audio-verified at that point. The 70 preview recordings
were then transcribed with **local Whisper** to find disagreements. Its
hypotheses were review candidates, not replacement labels, and agreed with the
two corrected examples. Ambiguous wording and grammar were retained.
A standalone run of at least three `N` characters
excluded 84 recordings from the full free-speech label subset. No LLM rewrote
the reference transcripts in this reconstruction.

`child_speech.cli.review_labels` provides a dependency-free version of the
candidate and approval steps. It reads the original label ZIP without modifying
it and refuses to overwrite an output directory. Run from the repository root:

```sh
export ASR_DATA_DIR="$PWD/.local-data/aihub541"
PYTHONPATH=child_speech_recognition/src python3 -m child_speech.cli.review_labels queue \
  --labels "$ASR_DATA_DIR/VL_eng_free_01.zip" \
  --suggestions "$ASR_DATA_DIR/local-asr-predictions.jsonl" \
  --output-dir "$ASR_DATA_DIR/review-queue-new"
```

`--suggestions` is optional. When supplied, each JSONL row needs
`audio_filename` (or `audio`) and `hypothesis`. A disagreement, duplicate
apostrophe, or explicit `NNN` marker enters `review-queue.jsonl`; none triggers
an automatic correction. Listen to the audio before approving uncertain cases.
The command writes the source ZIP SHA-256 to `summary.json`.

Create a **private** decisions file using that source hash. The following is a
format example with fictional text, not a released dataset label:

```json
{
  "source_sha256": "<summary.json source_sha256>",
  "corrections": [
    {
      "audio_filename": "example.wav",
      "before": "I can spel.",
      "after": "I can spell.",
      "reason": "clear spelling typo confirmed by reviewer",
      "status": "approved"
    }
  ]
}
```

```sh
PYTHONPATH=child_speech_recognition/src python3 -m child_speech.cli.review_labels apply \
  --labels "$ASR_DATA_DIR/VL_eng_free_01.zip" \
  --decisions "$ASR_DATA_DIR/approved-decisions.json" \
  --output-dir "$ASR_DATA_DIR/curated-new"
```

The command checks the source hash and exact original text, applies only
`approved` corrections, writes `eligible.jsonl` and `excluded.jsonl`, and
reports counts in `summary.json`. All outputs contain private label data and
belong outside Git. The new command documents the preparation rule; it was
not the script used during the historical training run and does not by itself
recreate the recorded Train/Validation/Test assignment.

## Experiments completed

All values below are **Validation WER** unless marked otherwise.

| Experiment | Best / designated WER | Decision |
|---|---:|---|
| Granite, AdamW, one epoch | 14.940% | Baseline for Granite experiments |
| Granite, short → medium → long, one epoch | 15.296% | Did not help |
| Granite, AdamW, up to three epochs | 13.522% | Best at 2.75 epochs |
| Parakeet, Transformers, three epochs | 11.101% | Best at epoch 3 |
| **Parakeet, NeMo, three epochs** | **10.777%** | **Selected at 2.75 epochs** |
| NeMo, warmup + cosine, peak LR 1e-4 | 11.083% | Retained the constant-LR model |

The peak-1e-5 scheduler trial was stopped early when the peak was changed to 1e-4;
it is not a completed comparator. The 1e-4 experiment changes both peak learning
rate and schedule relative to constant 1e-5; it does not isolate the scheduler effect.
No more training is running for this work. Historical artifacts are preserved under
local `.local-data` directories, outside Git.

## Selected NeMo recipe

- NVIDIA Parakeet TDT 0.6B v2, revision `ae9ad07059c7c739ffaf932226a8fe64ae2620b0`.
- RTX 5090; Python 3.13.14; PyTorch 2.14.0+cu130; NeMo 3.0.0.
- AdamW: LR 1e-5, betas (0.9, 0.999), eps 1e-8, weight decay 0; gradient clipping 1.
- FP32; TF32 disabled; microbatch 1, gradient accumulation 4.
- One epoch = 10,296 updates. Final partial batch has 3 utterances, scaled by 3.
- Same seeded shuffled order repeated each epoch. 72 BatchNorm buffers fixed;
  all model parameters trainable. Zero loss is valid; nonfinite/negative loss is rejected.
- Native NeMo dropout retained. SpecAugment and dither disabled. CUDA TDT loss:
  mean reduction, sigma 0, omega 0. No LR scheduler in the selected run.
- Validation every 2,574 updates; minimum Validation WER selects the checkpoint.
- Explicit PyTorch loop calling NeMo encoder, decoder, joint and CUDA loss;
  not the Lightning Trainer or an unmodified official training recipe.

Native NeMo and the Transformers port differ in dropout and implementation details.
Their pretrained Validation WER matched, but training differences cannot be attributed
solely to the loss backend.

## Speed

The same first 30 update batches were compared, with the first 5 excluded as warmup:
**0.740 seconds/update in Transformers versus 0.225 in NeMo (3.28×)**.
Both used FP32, microbatch 1 and accumulation 4. NeMo peak allocated memory was
10.06 GiB. This is a short training measurement, not whole-job speed or inference RTFx.
[Measurements](../results/speed.json)

## Final Test

The fixed 2.75-epoch NeMo checkpoint reached **8.497% WER / 4.541% CER**, compared
with pretrained **14.448% / 8.139%**. WER decreased 5.951 percentage points,
or 41.190% relative. Corpus scores use all 4,567 utterances; they are not averages
of the four README examples. This Test was observed in prior experiments and is not
an untouched external holdout. [Machine-readable result](../results/test.json)

![Results overview of the new AI Hub experiment. Test WER on the same 4,567 Test recordings: 14.45% before fine-tuning, 8.50% after. Two published model outputs: improved "Grandpa's house is in Soul." to "Grandpa's house is in Seoul" (word errors 1 → 0) and regressed "And Grandpa read me a book." to "And grandpa reads me a book" (word errors 0 → 1). Illustrative examples, not a random sample.](assets/asr-results-overview.svg)

The graphic is generated only from the public [Test metrics](../results/test.json)
and [transcript examples](../results/examples.json).

| Metric | Before fine-tuning | After fine-tuning |
|---|---:|---:|
| Word error rate ↓ | 14.45% | 8.50% |
| Character error rate ↓ | 8.14% | 4.54% |

WER counts substitutions, deletions and insertions against the reference words.
Word errors went down by 41.2% in relative terms.
[Exact metrics](../results/test.json) | [Validation record](../results/validation.json)

### Transcript examples

| Before | After | Word errors before | Word errors after |
|---|---|---:|---:|
| Grandpa's house is in Soul. | Grandpa's house is in Seoul | 1 | 0 |
| And Grandpa read me a book. | And grandpa reads me a book | 0 | 1 |

These are one improvement and one regression, picked to show what the outputs look like.
They are not a random sample; use the Test WER above for overall performance.
The references are the labels that ship with the dataset. [More examples and how they were picked](../results/examples.json)

### Caveats

This is not an official AI Hub benchmark score. The same Test data had been seen
in earlier experiments, so it is not a fresh external holdout either. Speakers were separated
by metadata; we did not check that each one is really a different person.

Text normalization: lowercase; curly apostrophe → ASCII; replace punctuation other
than apostrophes with spaces; collapse whitespace. No spelling, number or contraction
normalization. Thus `favourite` versus `favorite` is counted as a word error.

## How to run

### Prerequisites

Training needs a separate Linux/CUDA and NeMo environment and authorized AI Hub audio.
NeMo is not part of the shared application environment.
Follow the [environment and fixed-split setup](#run-the-code) first.

### Data preparation

1. Get authorized access to the [AI Hub dataset](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=541).
   Put the official Validation free-speech labels `VL_eng_free_01.zip` and audio
   `VS_eng_free_01.zip` in `.local-data/aihub541/`.
2. [Review labels](#label-review) and apply only approved changes.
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

### Build local listening examples with authorized audio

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

## Run the code

Use a **separate Linux/CUDA environment**. This runtime is not installed by root
`uv sync`; NeMo and the application dependencies have different requirements.
A complete package snapshot is in `requirements-nemo.lock.txt` as an environment
record, not a drop-in solver input: the historical torchaudio pairing was installed
without dependencies and tested for this workflow, not certified as generally compatible.

From the repository root on the CUDA host:

```sh
uv venv --python 3.13 .local-data/asr-nemo-venv
uv pip install --python .local-data/asr-nemo-venv/bin/python \
  'torch==2.14.0' --index-url https://download.pytorch.org/whl/cu130
uv pip install --python .local-data/asr-nemo-venv/bin/python \
  'nemo_toolkit[asr]==3.0.0' 'numba-cuda[cu13]' 'cuda-python>=13,<14' \
  'transformers==5.17.0' 'numpy==2.3.5' jiwer
uv pip install --python .local-data/asr-nemo-venv/bin/python --no-deps \
  'torchaudio==2.11.0' --index-url https://download.pytorch.org/whl/cu130
.local-data/asr-nemo-venv/bin/hf download nvidia/parakeet-tdt-0.6b-v2 \
  parakeet-tdt-0.6b-v2.nemo --revision ae9ad07059c7c739ffaf932226a8fe64ae2620b0
```

Prepare authorized `VS_eng_free_01.zip` and the recorded `splits/{train,validation,test}.jsonl`
in the data directory. Reference manifests and checkpoints are not distributed here.
Choose a new run directory to keep historical experiments intact:

```sh
export ASR_DATA_DIR="$PWD/.local-data/aihub541"
export ASR_RUN_DIR="$PWD/.local-data/asr-nemo-reproduction"
# Install the source package in the existing NeMo environment (repository root).
uv pip install --python .local-data/asr-nemo-venv/bin/python --no-deps -e child_speech_recognition

.local-data/asr-nemo-venv/bin/python -m child_speech.cli.train
# Run only after Validation selection is final:
.local-data/asr-nemo-venv/bin/python -m child_speech.cli.evaluate_test
```

`best.pt` holds the selected model; `resume.pt` stores model, optimizer, RNG and history.
Checkpoints are local trusted files. Restarting resumes the last saved quarter-epoch;
unsaved log rows are preserved separately and replayed. Keep the run directory private:
it contains predictions with reference labels.

Dependency-free report checks:

```sh
.local-data/asr-nemo-venv/bin/python -m unittest discover -s child_speech_recognition/tests
```

## Code layout

Python code lives in [`src/child_speech`](../src/child_speech).
Audio and model loading are in [`common/`](../src/child_speech/common), label candidates and approvals in [`data/`](../src/child_speech/data),
fine-tuning in [`training/`](../src/child_speech/training) and the fixed Test evaluation in [`evaluation/`](../src/child_speech/evaluation).
[`reporting/`](../src/child_speech/reporting) builds the before/after comparison, the results graphic and the local listening page, and [`cli/`](../src/child_speech/cli) holds the commands.
Public aggregate metrics are in [`results/`](../results).

## Checks

From the repository root, this checks the public results and example handling without ML dependencies:

```sh
PYTHONPATH=child_speech_recognition/src python3 -m unittest discover -s child_speech_recognition/tests -v
```

This checks that the results graphic matches the public JSON; drop `--check` to regenerate it:

```sh
PYTHONPATH=child_speech_recognition/src python3 -m child_speech.reporting.results_overview --check
```

## Model source

[Parakeet model and license](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2)
