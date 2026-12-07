# Presentation Attitude Assessment

[한국어](README.md)

This takes face and hand landmarks from one presentation video and classifies the speaker's attitude over the whole video as appropriate or inappropriate.
It is a rebuild of work I did at Creverse. No company code, data or weights are included.

## Run

No video is needed: the command generates synthetic coordinates and trains a small GRU on CPU for three epochs.

```sh
uv sync --locked
uv run --locked presentation-training-smoke \
  --output .local-data/presentation-attitude/demo
```

```text
epoch 1: train=0.729900 validation=0.554458
epoch 2: train=0.506110 validation=0.388161
epoch 3: train=0.354907 validation=0.280806
Synthetic pipeline check complete: 6 optimizer steps; no attitude performance claim.
```

The two classes are synthetic numerical patterns, so this run says nothing about real attitude accuracy.
The upload server, training and evaluation commands are under [How to run](docs/PIPELINE.en.md#how-to-run).

## Results

FFmpeg reads frames at 5 fps, MediaPipe extracts landmarks, the face center is subtracted and the result divided by face size, and then a three-frame moving average is applied.
These are the left index fingertip coordinates when the same frame was enlarged 1.4× and MediaPipe ran on each image separately.

![An original frame and its enlarged version, with extracted coordinates before and after normalization](docs/assets/landmark-normalization.en.png)

| Input image | Before `(X, Y)`, pixels | After `(X, Y)` |
|---|---:|---:|
| Original 1.00× | (449.8, 177.1) | (1.82, 1.10) |
| Enlarged 1.40× | (500.8, 202.0) | (1.85, 1.14) |

Positions and sizes that differ before normalization line up closely after it.
The hands are divided by the same face size, so their position relative to the face is kept.
The same smoothing helped with input jitter when I worked on the original product. Frames with missed detections are not filled in.

By default the server only extracts features. Appropriate or inappropriate predictions need a model trained on real attitude data.

Pipeline figures and formulas, model input and the code layout are in [docs/PIPELINE.en.md](docs/PIPELINE.en.md); the detailed guides, in Korean, start at [docs/README.md](docs/README.md).
The coordinates and figures come from an [MIT OpenCourseWare 9.00SC lecture](https://ocw.mit.edu/courses/9-00sc-introduction-to-psychology-fall-2011/resources/lecture-1-introduction/) and are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
