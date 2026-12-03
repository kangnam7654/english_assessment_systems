# Presentation Attitude Assessment

[한국어](README.md) | [Quick start](#quick-start) | [Documentation](docs/README.md) | [Repository layout](../docs/repository_structure.md)

## Overview

This takes one presentation video and classifies the speaker's attitude over the whole video as appropriate or inappropriate.
It looks only at face and hand movement.

It is a portfolio rebuild of work I did at Creverse, and it contains no company data, code or weights.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and run from the monorepo root.
No video is needed: the command generates synthetic coordinates and trains a small GRU on CPU for three epochs.

```sh
uv sync --locked
uv run --locked presentation-training-smoke \
  --output .local-data/presentation-attitude/demo
```

It generates 12 sequences, eight for training and four for validation, plus four separate test sequences.
Each sequence has shape `[8–20 frames, 1043]`. With the default settings the output looks like this:

```text
epoch 1: train=0.729900 validation=0.554458
epoch 2: train=0.506110 validation=0.388161
epoch 3: train=0.354907 validation=0.280806
Synthetic pipeline check complete: 6 optimizer steps; no attitude performance claim.
```

The model goes to `demo/training/best.pt` and the training log to `demo/training/summary.json`.
The two classes here are synthetic numerical patterns, so this run says nothing about real attitude accuracy.
Give every `--output` a new directory.

## Flow

```mermaid
flowchart LR
    A[Video] --> B[Face & hand landmarks]
    B --> C[Normalization & moving average]
    C --> D[GRU classifier]
    D --> E[Whole-video decision]
```

FFmpeg reads the video into NumPy, sampling at 5 fps, and MediaPipe extracts landmarks.
Coordinates are normalized in XY relative to the face and then smoothed with a moving average.
A PyTorch GRU that accepts variable-length videos does training and evaluation, reporting F1, ROC-AUC and per-video predictions.
Serving is a FastAPI app for uploading videos and fetching analysis results.

### Feature extraction (face and hands)

![Original video frame beside the face and hand landmarks extracted by MediaPipe](docs/assets/mediapipe-landmarks.png)

<sub>Image source: <a href="https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/resources/lecture-1-introduction/">MIT OpenCourseWare, 9.00SC Lecture 1 (Fall 2011)</a>.
Adapted with landmark overlays and explanatory labels; this image is distributed under
<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>.</sub>

Each sampled frame becomes a set of face and hand coordinates.
Green points are the 478 face landmarks and orange points are the 21 landmarks on each hand.
The image is real detector output for one frame. The classifier uses the X and Y coordinates of each point.

### Preprocessing

#### 1. Normalizing for camera distance

Someone closer to the camera looks bigger. Subtracting the face center and dividing by face size takes most of
that difference out. The hands are scaled the same way as the face, so their position relative to the face is kept.

$$
\mathbf{p}' = \frac{\mathbf{p} - \mathbf{c}}{\sqrt{w_f h_f}}
$$

$\mathbf{p}$ is the landmark's pixel coordinate and $\mathbf{c}$ is the face bounding-box center.
$w_f$ and $h_f$ are the width and height of the box enclosing the face landmarks.

![An original frame and its enlarged version, with extracted coordinates before and after normalization](docs/assets/landmark-normalization.en.png)

I enlarged the same frame by 1.4× and ran MediaPipe separately on both images.
Positions and sizes that differ before normalization line up closely after it.
The numbers below are the measured coordinates of the left index fingertip, the larger dot in the image.

| Input image | Before `(X, Y)` · pixels | After `(X, Y)` |
|---|---:|---:|
| Original · 1.00× | (449.8, 177.1) | (1.82, 1.10) |
| Enlarged · 1.40× | (500.8, 202.0) | (1.85, 1.14) |

<sub>The MIT OpenCourseWare frame credited above was enlarged and its landmarks re-extracted for this visualization.
This image is also distributed under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>.</sub>

#### 2. Moving average against jitter

Detected landmarks wobble a little from frame to frame. Each normalized X/Y coordinate is averaged over
the previous, current and next frame. The whole video is uploaded at once, so the next frame is available.

$$
\bar{\mathbf{p}}_t = \frac{\mathbf{p}'_{t-1} + \mathbf{p}'_t + \mathbf{p}'_{t+1}}{3}
$$

The average is taken only when all three samples belong to the same valid tracking segment.
At gaps and segment boundaries the current coordinate is kept as is, and missing coordinates stay missing.

![An enlarged real right-hand landmark sequence before and after the moving average](docs/assets/landmark-smoothing.en.gif)

These are right-hand coordinates from a real video, before smoothing on the left and after on the right.
The dashed trail follows the index fingertip.
The same smoothing helped with input jitter when I worked on the original product.

[Coordinate averaging: a numerical example](docs/assets/landmark-smoothing.en.png)

<sub>Landmarks derived from the MIT OpenCourseWare lecture credited above.
This GIF and the numerical example are also distributed under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>.</sub>

[Preprocessing implementation and rules](docs/guides/preprocessing.md)

### Model input

A video becomes a time-ordered coordinate sequence of shape `[T, 1043]`.
`T` is the number of sampled frames; a one-minute video gives about 300 frames at 5 fps.

The 1,043 values per frame are face X/Y (478 × 2 = 956), left hand X/Y (21 × 2 = 42), right hand X/Y (21 × 2 = 42)
and 3 flags that say whether the face, left hand and right hand are usable.
Unusable parts are filled with zeros and their flags are set to zero.

Videos of different lengths are padded at the end into `[B, T_max, 1043]` batches.
`B` is the number of videos in the batch and `T_max` is its longest sequence length.
The GRU also gets each video's real length, so it skips the padding.

```text
Coordinate sequence → GRU(hidden=32) → final state → Linear → one decision per video
```

## How to run

### Prerequisites

You need [uv](https://docs.astral.sh/uv/) and Python 3.13; install dependencies with `uv sync --locked`.
Video processing needs FFmpeg, with `ffmpeg` and `ffprobe` on `PATH`. The upload UI needs Node.js and npm.

Run the commands below from the monorepo root as well.

### Server

In terminal 1, build the UI and start the upload API:

```sh
npm ci --prefix presentation_attitude_assessment/frontend
npm run build --prefix presentation_attitude_assessment/frontend
uv run --locked presentation-serve
```

In terminal 2, start the video analysis process:

```sh
uv run --locked presentation-worker
```

Upload a video at [localhost:43187/ui/](http://127.0.0.1:43187/ui/).
When analysis finishes, the page shows face and hand detection rates and the share of usable features.

By default the server only extracts features. To get appropriate or inappropriate predictions you need a model trained
on real attitude data; the synthetic model from the quick start won't do.
[Serving configuration](docs/guides/serving.md)

### Train

This trains on Mac MPS with the data from the quick start.
The manifest lists sequence paths, labels and the training/validation split.

```sh
DEMO_DIR=.local-data/presentation-attitude/demo
uv run --locked presentation-train \
  --manifest "$DEMO_DIR/data/manifest.json" \
  --output "$DEMO_DIR/training-mps" \
  --epochs 3 --batch-size 4 --device mps
```

Use `--device cpu` if MPS is unavailable. For real videos, build the manifest from extracted sequences
and reviewed attitude labels.
[Training data format and settings](docs/guides/gru_training.md)

### Test

This evaluates the model saved in the Train step on the four test sequences that were left out of training.
`--device auto` picks MPS when it is available and CPU otherwise.

```sh
DEMO_DIR=.local-data/presentation-attitude/demo
uv run --locked presentation-evaluate \
  --checkpoint "$DEMO_DIR/training-mps/best.pt" \
  --manifest "$DEMO_DIR/test-data/manifest.json" \
  --training-manifest "$DEMO_DIR/data/manifest.json" \
  --output "$DEMO_DIR/evaluation" \
  --device auto
```

Results land in `demo/evaluation/`: `summary.json` has accuracy, precision, recall, F1, ROC-AUC and the confusion matrix,
`predictions.jsonl` has the label, prediction and probability for each sequence, and `misclassifications.jsonl` lists the misclassified ones.

These metrics come from synthetic data. Measuring real performance needs a separate test set with attitude labels.
[Evaluation and interpreting results](docs/guides/evaluation.md)

<details>
<summary>Extract features from your own video via CLI</summary>

Replace the input path with your own video:

```sh
uv run --locked presentation-process /path/to/video.mp4 \
  --output .local-data/presentation-attitude/my-video \
  --fps 5 --window 3
```

The first run downloads and verifies the MediaPipe models.
Per-frame coordinates go to `sequence.jsonl` and the processing summary to `summary.json`.
[Output format](docs/guides/whole_video_pipeline.md)

</details>

## Explore the code

Python code lives in [`src/presentation_attitude`](src/presentation_attitude).
The model and inference are in [`models/`](src/presentation_attitude/models), data and preprocessing in [`data/`](src/presentation_attitude/data),
and end-to-end runs in [`pipelines/`](src/presentation_attitude/pipelines).
Video input and tracking are in [`vision/`](src/presentation_attitude/vision), the API and worker in [`serving/`](src/presentation_attitude/serving).

See also [Architecture and public interfaces](docs/guides/python_structure.md), [Annotation guide](docs/guides/presentation_attitude.md)
and [Data availability](docs/data/data_access_review.md). The detailed guides are in Korean for now.

## Checks

```sh
uv run --locked python -m unittest discover -s presentation_attitude_assessment/tests -v
```

75 tests passed on 2026-09-26. They cover video input, preprocessing, training, evaluation and job processing.
[Verification details and lint commands](docs/guides/python_structure.md#검사-명령)

[← Back to the monorepo](../README.en.md)
