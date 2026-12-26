# How the hosting service builds and starts the app.
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# The host chooses the port. One process only: the rate limiter lives in its memory.
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
