# Karınca-Frekans Web Sunucusu — Bulut Dağıtım (Render / Hugging Face Spaces)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY karinca_frekans ./karinca_frekans
COPY pyproject.toml README.md KAYNAKCA_VE_YZ_BEYANI.md ./

EXPOSE 7860

CMD ["sh", "-c", "uvicorn karinca_frekans.server:app --host 0.0.0.0 --port ${PORT:-7860}"]
