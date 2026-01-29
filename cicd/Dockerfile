##############
# Base Image #
##############
FROM python:3.11-slim

USER root

WORKDIR /app

# Copy requirements first for better caching
COPY py/requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY py/ .

# Create cache and logs directories
RUN mkdir -p /app/cache /app/logs

# Set ownership and permissions for non-root user (UID 1000)
RUN chown -R 1000:1000 /app && \
    chmod -R +x /app

# Switch to non-root user
USER 1000

# Run the application
CMD ["python", "app.py"]
