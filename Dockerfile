# The app with its knowledge baked in. Personal data is not in here: mount a folder on /data.
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 TZ=Europe/Amsterdam

WORKDIR /srv
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .
RUN python tools/build_knowledge.py && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app && install -d -o 10001 -g 10001 /data

# SOUS_CHEF_HOSTS: the names it may answer to, with spaces between them. Without it only localhost works.
ENV SOUS_CHEF_BIND=0.0.0.0 SOUS_CHEF_PRIVATE=/data
USER 10001
EXPOSE 8017
CMD ["python", "-m", "app"]
