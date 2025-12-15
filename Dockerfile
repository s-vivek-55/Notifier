# Use a lightweight Python Linux image
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Copy your code into the container
COPY . /app

# Install dependencies (We removed pywin32)
RUN pip install flask requests

# Expose the port Flask runs on
EXPOSE 5000

# Run the application
CMD ["python", "app.py"]