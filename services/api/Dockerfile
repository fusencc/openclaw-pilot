FROM python:3.12.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN addgroup --system insightpilot && adduser --system --ingroup insightpilot insightpilot
WORKDIR /app
COPY services/api /app/services/api
RUN pip install --no-cache-dir /app/services/api
USER insightpilot
EXPOSE 8000
CMD ["uvicorn", "insightpilot.main:app", "--host", "0.0.0.0", "--port", "8000"]
