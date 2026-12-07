FROM python:3.10-slim

# Code lives in /app, NOT /work: the arkiverse runner bind-mounts each run's
# workspace onto /work, which would hide anything the image put there.
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy your existing, unmodified package and install it
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .

# Copy the plugin entrypoint
COPY run.py .

ENTRYPOINT ["python", "/app/run.py"]
