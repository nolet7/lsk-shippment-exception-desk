FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src src
COPY data data
USER 65534:65534
CMD ["python", "-m", "uvicorn", "src.showcase:app", "--host", "0.0.0.0", "--port", "8080"]
