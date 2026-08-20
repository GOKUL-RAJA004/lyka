FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY salesflow/ ./salesflow/

ENV PYTHONPATH=/app
ENV FLASK_ENV=production

RUN python -m salesflow.seed

EXPOSE 5000
CMD ["python", "-m", "salesflow.app"]
