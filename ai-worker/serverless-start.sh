#!/bin/bash
set -euo pipefail
umask 077
echo "Starting PuckBunker worker"
cd "$(mktemp -d)"
export PB_YOLOX="$PWD/person.onnx" PB_OCR="$PWD/rec.onnx"
python -m pip install -q --target .deps --no-cache-dir runpod 'onnxruntime-gpu==1.22.0' opencv-python-headless
echo "Installed runtime"
python -m pip download --no-deps rapidocr-onnxruntime==1.4.4 -q
python -m zipfile -e rapidocr*.whl ocr
cp ocr/rapidocr_onnxruntime/models/ch_PP-OCRv4_rec_infer.onnx rec.onnx
curl -fsSL --retry 2 https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx -o person.onnx
sha256sum -c <<'SUM'
c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063  person.onnx
48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b  rec.onnx
SUM
[[ "$PB_REV" =~ ^[0-9a-f]{40}$ ]]
for name in serverless period_job broadcast maroon black_gold combine dense evidence game identity jersey panel_reads pan_reentry blue_line recover reel track panel_tracker jersey_reader reader_fallback reader_field reader_evidence reader_probe; do
    curl -fsSL --retry 2 "https://raw.githubusercontent.com/colinzappia/puck-bunker/$PB_REV/ai-worker/$name.py" -o "$name.py"
done
export PYTHONPATH="$PWD/.deps:${PYTHONPATH:-}"
echo "Launching queue handler"
if [[ "${PB_PERIOD_JOB:-0}" == 1 ]]; then exec python -u period_job.py; fi
exec python -u serverless.py
