FROM python:3.12-slim

ENV OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt constraints-runtime.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip==26.3 \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

COPY . .

RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app
USER appuser

RUN python -m scripts.check_model_parity

CMD alembic upgrade head && python -m app.utils.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
