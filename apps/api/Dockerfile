FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-runtime.txt .
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements-runtime.txt \
    && python -m pip check \
    && useradd --create-home --uid 10001 --user-group appuser
COPY app ./app
USER appuser
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
