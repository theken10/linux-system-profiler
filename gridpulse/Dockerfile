FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src
WORKDIR /app

RUN addgroup --system gridpulse && adduser --system --ingroup gridpulse gridpulse
COPY pyproject.toml README.md ./
COPY src ./src
COPY dashboard ./dashboard
RUN pip install --no-cache-dir . && mkdir -p /app/data && chown -R gridpulse:gridpulse /app

USER gridpulse
EXPOSE 8000
CMD ["uvicorn", "gridpulse.api:app", "--host", "0.0.0.0", "--port", "8000"]
