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

# Determine architecture and download Microsoft ODBC Driver 18
RUN curl -O https://download.microsoft.com/download/e/4/e/e4e67866-dffd-428c-aac7-8d28ddafb39b/msodbcsql17_17.10.5.1-1_amd64.apk && \
    curl -O https://download.microsoft.com/download/e/4/e/e4e67866-dffd-428c-aac7-8d28ddafb39b/mssql-tools_17.10.1.1-1_amd64.apk

# Install Microsoft ODBC Driver and tools
RUN apk add --allow-untrusted msodbcsql17_17.10.5.1-1_amd64.apk && \
    apk add --allow-untrusted mssql-tools_17.10.1.1-1_amd64.apk


RUN rm -f msodbcsql17_17.10.5.1-1_amd64.apk mssql-tools_17.10.1.1-1_amd64.apk && \
    apk del bash curl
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
