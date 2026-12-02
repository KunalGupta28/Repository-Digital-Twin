FROM python:3.11-slim

WORKDIR /app

# Install git for PyDriller parsing
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-ingestion.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-ingestion.txt

COPY . .

EXPOSE 8000

CMD ["python", "scripts/entrypoint.py"]
