# Start with a lightweight Linux image that includes Python 3.12.
FROM python:3.12-slim

# Use /app as the working directory for the application.
WORKDIR /app

# Copy the dependency list first so Docker can reuse the installation
# when only the application code or model files change.
COPY requirements-serving.txt .

# Install the OpenMP runtime used by XGBoost and the pinned Python packages.
# Remove package lists afterward to keep the image small.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --upgrade --timeout 120 --retries 10 "pip>=25.2,<27" \
    && python -m pip install --no-cache-dir --timeout 120 --retries 10 \
        --resume-retries 10 -r requirements-serving.txt

# Copy the application source code into /app/src.
COPY src ./src

# Copy the model files used by the churn prediction API.
COPY models/week5_serving ./models/week5_serving

# Set the project root, skip writing .pyc files, and show Python logs immediately.
ENV CHURN_PROJECT_ROOT=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Create a non-root user with a home directory.
RUN useradd --create-home appuser

# Run the API and its health check as this user.
USER appuser

# Document the port the API listens on. To access it from your computer,
# publish the port when starting the container, e.g. with -p 8000:8000.
EXPOSE 8000

# Allow 30 seconds for startup, then check /health every 10 seconds.
# The HTTP request times out after 3 seconds. Docker allows 5 seconds for
# the whole check and marks the container unhealthy after 3 consecutive failures.
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

# Start Uvicorn, load the FastAPI object named "app" from src/api/main.py,
# and listen on port 8000 on all network interfaces inside the container.
CMD ["python", "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]