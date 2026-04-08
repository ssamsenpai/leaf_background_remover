# Leaf Background Remover

A preprocessing tool for the Holy Basil (Tulsi) medicinal plant health monitoring AI system. It accepts a raw leaf photograph, removes the background using **center-aware GrabCut segmentation** (OpenCV), and produces a clean **384 × 384 px RGB image on a pure white background** — the exact input format expected by the downstream classification model.

Unlike neural-network-based removers, this pipeline exploits a hard constraint of the dataset: **the target leaf is always in the center of the frame**. GrabCut uses that center rectangle as a foreground hint and builds color models from the image itself, so it naturally separates the center leaf from overlapping neighbors without any model downloads.

---

## Installation

```bash
cd leaf_preprocessor
pip install -r requirements.txt
```

> Python 3.9+ recommended. No model download required — processing starts instantly.

---

## Running

```bash
uvicorn main:app --reload
```

Then open your browser at **http://localhost:8000**.

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Web UI |
| `POST` | `/process` | Upload an image, get back base64 JSON |
| `GET` | `/download/{filename}` | Download a processed PNG |
| `GET` | `/health` | Health check |

### `POST /process` — response shape

```json
{
  "original_b64":      "<base64 PNG>",
  "processed_b64":     "<base64 PNG>",
  "original_size":     [width, height],
  "processed_size":    [384, 384],
  "processing_time_ms": 120,
  "download_filename": "abc123.png"
}
```

---

## How the segmentation works

1. **Pad to square** — balanced input for GrabCut
2. **CLAHE** (Contrast Limited Adaptive Histogram Equalization on L channel) — boosts local contrast tile-by-tile so overlapping green leaves become distinguishable
3. **GrabCut** with center rectangle (inner 65 % of image) as foreground hint — builds color Gaussian Mixture Models and optimizes a min-cut graph
4. **Morphological cleanup** — fills holes (leaf veins), removes fringe noise, smooths edges
5. **Mask applied to original colors** — the enhanced image is only used for segmentation; the output retains natural colors
6. **Crop → pad → 384×384** — no stretching

## Tips for best results

- **Center the leaf in the frame** — this is the core assumption the algorithm relies on
- **Some contrasting background helps** — even a slightly different-colored surface behind the leaf improves the color model GrabCut builds
- If the leaf is extremely close-up with no background visible at the edges, results will be limited regardless of algorithm

## Tunable parameters (`processor.py`)

| Parameter | Default | Effect |
|---|---|---|
| `frac` in `_grabcut_center_mask` | `0.65` | Increase to treat more of the image as foreground |
| `clipLimit` in `_apply_clahe` | `2.5` | Increase for more aggressive contrast boost |
| CLOSE `iterations` | `3` | Increase to fill larger holes in the mask |
| `padding` in `_crop_to_content` | `10 px` | Increase for more white space around the leaf |
