# Monday explainer source

From the `hq-tv` checkout on macOS, run the local renderer with Python 3.9 or newer.

```bash
bash docs/room-guide/source/render.sh
```

The script uses the room’s local Kokoro voice when the Monday checkout, model, and `~/monday-venv` are available. The macOS Reed voice speaks any fallback lines. The video also uses system fonts. The script installs the pinned Python dependencies into a temporary directory, synthesizes speech and music locally, and writes `docs/room-guide/how-monday-works.mp4`. To reuse a Python environment with those dependencies, set `MONDAY_VIDEO_PYTHON` to the interpreter’s absolute path. Set `MONDAY_VOICE_PYTHON` to use a different matching Monday voice environment. Pass a different output path as the first argument to keep the shipped video in place.

- Edit the spoken lines, captions, and scene titles in `narration.json`. ` || ` separates an optional pronunciation spelling from the on-screen caption.
- Edit the matching scene index in `render.py` to change diagrams. `make_audio.py` derives cuts from the generated voice takes and mixes the original score.
- The screen recording comes from the adjacent [`finance-scene-demo.gif`](../../reviews/room-voice/finance-scene-demo.gif) and uses synthetic fixtures. Finance captures in the video carry a sample-data label.

To generate a review sheet without encoding another MP4, pass `--stills` with an absolute directory and `--preview` after the output path.
