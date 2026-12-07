#!/bin/bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
room_dir="$(dirname -- "$source_dir")"
output="${1:-$room_dir/how-monday-works.mp4}"
if [[ $# -gt 0 ]]; then shift; fi
case "$output" in
  /*) ;;
  *) output="$PWD/$output" ;;
esac
mkdir -p -- "$(dirname -- "$output")"

# Keep synthesized audio, timing, and encoder dependencies outside the checkout.
build_dir="$(mktemp -d "${TMPDIR:-/tmp}/monday-explainer.XXXXXX")"
trap 'rm -rf -- "$build_dir"' EXIT
if [[ -n "${MONDAY_VIDEO_PYTHON:-}" ]]; then
  python="$MONDAY_VIDEO_PYTHON"
else
  python3 -m venv "$build_dir/venv"
  python="$build_dir/venv/bin/python"
  "$python" -m pip --disable-pip-version-check install -q -r "$source_dir/requirements.txt"
fi

# Avoid writing raw takes and intermediates next to the release video.
cp -- "$source_dir/narration.json" "$build_dir/"
ln -s -- "$room_dir/../reviews/room-voice/finance-scene-demo.gif" "$build_dir/source.gif"
(
  cd -- "$build_dir"
  monday_python="${MONDAY_VOICE_PYTHON:-$HOME/monday-venv/bin/python}"
  if [[ -z "${MONDAY_KOKORO_TAKES:-}" && -x "$monday_python" ]]; then
    if ! "$monday_python" "$source_dir/synthesize_monday.py" narration.json kokoro; then
      printf '%s\n' 'Kokoro is unavailable. Using the macOS Reed voice for missing lines.' >&2
    fi
  fi
  "$python" "$source_dir/make_audio.py"
  "$python" "$source_dir/render.py" "$output" "$@"
)
