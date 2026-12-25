FROM python:3.11.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . ./hrms/

ENV PYTHONPATH=/app
ENV FLASK_DEBUG=0
ENV DATA_DIR=/app/data

RUN mkdir -p /app/data && python -m hrms.seed

EXPOSE 5001

CMD ["sh", "-c", "gunicorn 'hrms.app:create_app()' --bind 0.0.0.0:${PORT:-5001} --workers 2"]
