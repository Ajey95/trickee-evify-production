# Qualified target: Linux/amd64 CPython 3.12. Both stages share the same ABI.
FROM --platform=linux/amd64 python:3.12-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS pqbuilder

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       gcc=4:14.2.0-1 libc6=2.41-12+deb13u6 libc-bin=2.41-12+deb13u6 \
       libc6-dev=2.41-12+deb13u6 libc-dev-bin=2.41-12+deb13u6 \
       libpq-dev=17.12-0+deb13u1 libssl-dev=3.5.10-1~deb13u1 \
    && mkdir -p /native-build /wheelhouse \
    && dpkg-query -W > /native-build/builder-packages.txt \
    && cp /etc/apt/sources.list.d/debian.sources /native-build/builder-debian.sources \
    && pg_config --version > /native-build/pg-config.txt \
    && python -c "import pathlib,sysconfig; assert (pathlib.Path(sysconfig.get_path('include'))/'Python.h').is_file()" \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --only-binary=:all: --no-cache-dir pip==26.3 setuptools==84.2.1 \
    && python -m pip wheel --no-cache-dir --no-deps --no-build-isolation --wheel-dir /wheelhouse \
       'https://files.pythonhosted.org/packages/ed/76/7b4383014be0fcc6c1c0e24292845a14e1672cf17fca62ca0a2bd5f4563d/psycopg2_binary-2.9.13.tar.gz#sha256=e324ecf60f952d21dd11413b8bbed0951bbd99579a06fd06f28bfc37737cd373' \
    && sha256sum /wheelhouse/* > /native-build/wheel-sha256.txt

FROM --platform=linux/amd64 python:3.12-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libc6=2.41-12+deb13u6 libc-bin=2.41-12+deb13u6 \
       passwd=1:4.17.4-2+deb13u1 login.defs=1:4.17.4-2+deb13u1 \
       libzstd1=1.5.7+dfsg-1+deb13u1 libpq5=17.12-0+deb13u1 \
       libssl3t64=3.5.10-1~deb13u1 openssl=3.5.10-1~deb13u1 \
       openssl-provider-legacy=3.5.10-1~deb13u1 \
    && mkdir -p /opt/native-runtime-build \
    && dpkg-query -W > /opt/native-runtime-build/runtime-packages.txt \
    && cp /etc/apt/sources.list.d/debian.sources /opt/native-runtime-build/runtime-debian.sources \
    && rm -rf /var/lib/apt/lists/*
COPY --from=pqbuilder /native-build/ /opt/native-runtime-build/
COPY --from=pqbuilder /wheelhouse/ /wheelhouse/
COPY requirements.txt constraints-runtime.txt ./
# The explicit local wheel and real requirements must resolve together.
RUN python -m pip install --only-binary=:all: --no-cache-dir --upgrade pip==26.3 \
    && python -m pip install --only-binary=:all: --no-cache-dir \
       /wheelhouse/psycopg2_binary-2.9.13-cp312-cp312-linux_x86_64.whl -r requirements.txt \
    && python -m pip check \
    && python -m pip freeze --all > /opt/native-runtime-build/python-packages.txt \
    && sha256sum requirements.txt constraints-runtime.txt > /opt/native-runtime-build/requirements-sha256.txt \
    && python -c "import ensurepip; from pathlib import Path; [p.unlink() for p in (Path(ensurepip.__file__).parent/'_bundled').glob('pip-*.whl')]"
# This immutable runtime supports installed pip, not ensurepip/venv pip seeding.
COPY . .
RUN useradd --no-log-init --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

RUN python -m scripts.check_native_runtime \
    && python -m scripts.check_model_parity
# Keep the credential-safe Uvicorn-only launcher; migrations are a separate job.
CMD ["python", "-m", "scripts.serve"]
