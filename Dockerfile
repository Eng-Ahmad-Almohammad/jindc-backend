# Build Stage
FROM python:3.12-alpine AS build

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /code

ARG DJANGO_ENV_ARG=development

# Install system dependencies
RUN apk add --no-cache \
    gcc \
    g++ \
    unixodbc-dev \
    libpq


# Copy requirements
COPY requirements/ /code/requirements/

# Install dependencies
RUN if [ "$DJANGO_ENV_ARG" != "development" ]; then \
        pip install --no-cache-dir -r requirements/base.txt; \
    else \
        pip install --no-cache-dir -r requirements/development.txt; \
    fi

# Final Stage
FROM python:3.12-alpine AS final

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Create a non-root user and group
RUN addgroup -S appgroup && adduser -S appuser -G appgroup

WORKDIR /code

# Install system dependencies
RUN apk add --no-cache \
    gnupg \
    unixodbc \
    libpq \
    bash \
    curl \
    gettext

# Copy installed packages from the build stage
COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages

# Copy the application code
COPY . /code/

# Clean up unnecessary files
RUN apk cache clean && rm -rf /var/cache/apk/*

# Set permissions for the non-root user
RUN chown -R appuser:appgroup /code

# Switch to the non-root user
USER appuser
RUN chmod +x /code/entrypoint.sh
