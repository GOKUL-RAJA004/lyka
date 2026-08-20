FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY hrms/ ./hrms/

ENV PYTHONPATH=/app
ENV FLASK_ENV=production

RUN python -m hrms.seed

EXPOSE 5001
CMD ["python", "-m", "hrms.app"]
