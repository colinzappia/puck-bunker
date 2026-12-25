FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PB_DEVICE=cpu PB_PRIVATE=/var/lib/puck/jobs PB_YOLOX=/models/person.onnx PB_OCR=/models/rec.onnx
WORKDIR /app
COPY requirements-cpu.txt *.py ./
RUN --mount=type=secret,id=ca,required=false set -eu; \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    apt-get update; apt-get install -y --no-install-recommends ffmpeg libgomp1; \
    rm -rf /var/lib/apt/lists/*; \
    pip install --no-cache-dir -r requirements-cpu.txt; \
    useradd -m -u 10001 scout; install -d -o scout -g scout -m 700 /var/lib/puck
USER scout
CMD ["python","-m","uvicorn","service:app","--host","0.0.0.0","--port","8080","--no-access-log"]
