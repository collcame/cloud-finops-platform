FROM python:3.12-slim

# Python runtime configuration
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

# Copy application source and demonstration datasets
COPY app.py overview.py ./
COPY .streamlit/ ./.streamlit/
COPY pages/ ./pages/
COPY services/ ./services/
COPY scripts/ ./scripts/
COPY data/ ./data/
COPY tests/ ./tests/

# Create an unprivileged application user
RUN useradd --create-home --uid 10001 finops \
    && mkdir -p /app/reports \
    && chown -R finops:finops /app

USER finops

EXPOSE 8501

# Streamlit health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"

# Start the Streamlit application
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
