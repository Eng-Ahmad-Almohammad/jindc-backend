# =========================
# Build Stage
# =========================
FROM python:3.12-slim AS build

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /code

ARG DJANGO_ENV_ARG=development

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    unixodbc-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements first (better caching)
COPY requirements/ /code/requirements/

# Upgrade pip first (important for torch resolution)
RUN pip install --upgrade pip

# Install Python dependencies
RUN if [ "$DJANGO_ENV_ARG" != "development" ]; then \
        pip install --no-cache-dir -r requirements/base.txt; \
    else \
        pip install --no-cache-dir -r requirements/development.txt; \
    fi


# =========================
# Final Stage
# =========================
FROM python:3.12-slim AS final

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /code

# Create non-root user
RUN groupadd -r appgroup && useradd -r -g appgroup appuser

# Install runtime dependencies only
RUN apt-get update && apt-get install -y \
    libpq-dev \
    unixodbc \
    gnupg \
    bash \
    curl \
    gettext \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from build stage
COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=build /usr/local/bin /usr/local/bin

# Copy project files
COPY . /code/

# Set permissions
RUN chown -R appuser:appgroup /code

USER appuser

# Ensure entrypoint is executable
RUN chmod +x /code/entrypoint.sh

# Default command (you can override in docker-compose)
CMD ["/code/entrypoint.sh"]