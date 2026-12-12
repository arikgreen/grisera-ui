FROM python:3.11-slim

RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends pandoc fonts-dejavu-core > /dev/null \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -q -r /tmp/requirements.txt

WORKDIR /bench
