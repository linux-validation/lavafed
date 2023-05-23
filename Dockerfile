FROM debian:bullseye-slim

ARG lavafed_version=""

LABEL maintainer="Rémi Duraffort <remi.duraffort@linaro.org>"

ENV DEBIAN_FRONTEND noninteractive

# Install dependencies
RUN apt-get update -q ;\
    apt-get install --no-install-recommends --yes gunicorn3 libjs-jquery python3 python3-pip python3-django python3-jinja2 python3-psycopg2 python3-requests python3-svgwrite python3-tz python3-voluptuous python3-yaml ;\
    python3 -m pip install --upgrade whitenoise sentry-sdk==1.21 ;\
    # Cleanup
    apt-get clean ;\
    rm -rf /var/lib/apt/lists/*

# Add lavafed sources
WORKDIR /app/
COPY manage.py /app/manage.py
COPY lavafed/ /app/lavafed/

# Create the django project
RUN chmod 775 /app ;\
    # Migrate and collect static files
    echo "STATIC_ROOT = '/app/static'" >> /app/lavafed/settings.py && \
    python3 manage.py migrate --noinput && \
    python3 manage.py collectstatic --noinput && \
    echo "$lavafed_version" > /app/VERSION

COPY share/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
