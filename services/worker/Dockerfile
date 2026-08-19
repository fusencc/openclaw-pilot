FROM mcr.microsoft.com/playwright/python:v1.55.0-noble

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system insightpilot && useradd --system --gid insightpilot --create-home insightpilot
WORKDIR /app
COPY services/api /app/services/api
COPY services/worker /app/services/worker
RUN pip install --no-cache-dir /app/services/api /app/services/worker
USER insightpilot
CMD ["python", "-m", "insightpilot_worker.main"]
