# API, tahmin işçisi, veri temizliği ve migration aynı imajı kullanır
FROM python:3.12.16-slim AS build
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /venv && /venv/bin/pip install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && /venv/bin/pip uninstall -y pip

FROM python:3.12.16-slim
# libgomp1: LightGBM. Güvenlik yamaları için taban paketleri de yükseltilir.
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* && pip uninstall -y pip \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /venv /venv
WORKDIR /srv/backend
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp NUMBA_CACHE_DIR=/tmp/numba
USER app
CMD ["python", "-m", "app.serve"]
