FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir 'fastapi>=0.110,<1' 'pydantic>=2,<3' 'uvicorn>=0.27,<1'
COPY capstone capstone
USER 65534:65534
CMD ["python", "-m", "uvicorn", "capstone.accrual.service:app", "--host", "0.0.0.0", "--port", "8080"]
