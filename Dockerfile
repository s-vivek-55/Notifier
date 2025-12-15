# Use a lightweight Python Linux image
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Copy your code into the container
COPY . /app

# Install dependencies (We removed pywin32)
RUN pip install flask requests

# Create a non-root user
RUN adduser --disabled-password --uid 1000 flaskuser

# Change ownership of app files
RUN chown -R flaskuser:flaskuser /app

# Switch to non-root user
USER flaskuser

# Expose the port Flask runs on
EXPOSE 5000

# Run the application
CMD ["python", "app.py"]