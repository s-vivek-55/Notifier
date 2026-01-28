FROM python:3.11-slim

WORKDIR /app

# Copy requirements first for better caching
COPY py/requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY py/ .

# Create cache directory
RUN mkdir -p /app/cache

# Run the application
CMD ["python", "app.py"]
