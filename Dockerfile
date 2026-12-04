FROM python:3.13.2-slim

WORKDIR /app

COPY src/ src/
COPY data/ data/

CMD ["python", "src/main.py"]