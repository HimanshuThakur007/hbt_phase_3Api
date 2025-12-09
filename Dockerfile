# Use an official Python runtime as a parent image
FROM python:3.9-slim

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file into the container at /app
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
# --no-cache-dir reduces image size
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code into the container at /app
COPY . .

# Make port 5000 available to the world outside this container
EXPOSE 5000

# Define environment variables for production
ENV FLASK_APP=wsgi:app
ENV FLASK_ENV=production

# Run the command to start the Gunicorn server when the container launches
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "wsgi:app"]
