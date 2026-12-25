FROM python:3.11.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./salesflow/

ENV PYTHONPATH=/app
ENV FLASK_DEBUG=0
ENV DATA_DIR=/app/data

RUN mkdir -p /app/data && python -m salesflow.seed

EXPOSE 5000

CMD ["sh", "-c", "gunicorn 'salesflow.app:create_app()' --bind 0.0.0.0:${PORT:-5000} --workers 2"]
