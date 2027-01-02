# backend/Dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# curl: the health check of docker-compose. Every package comes ready-made, no compiler.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --no-cache-dir --only-binary :all: -r requirements.txt

# Copy backend source
COPY . /app
# Translated once here instead of by each worker at every start.
RUN python -m compileall -q /app

# Default envs (Render will override as needed)
ENV FLASK_ENV=production
ENV MONGO_URI=mongodb://mongo:27017/NFG

# Add our start script and make it executable
COPY starter.sh /app/starter.sh
RUN chmod +x /app/starter.sh


EXPOSE 8000

# Use the wrapper script via /bin/sh so local bind mounts do not require an executable bit
CMD ["/bin/sh", "/app/starter.sh"]
