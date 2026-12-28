# Runs validate_dataset.py on a dataset folder mounted at /data.
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY validate_dataset.py .

# The validator only reads files, so it does not need root rights.
USER nobody

ENTRYPOINT ["python", "validate_dataset.py"]
CMD ["/data"]
