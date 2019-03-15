FROM debian:buster-slim

LABEL maintainer="Rémi Duraffort <remi.duraffort@linaro.org>"

ENV DEBIAN_FRONTEND noninteractive


# Install dependencies
RUN apt-get update -q && \
    apt-get install --no-install-recommends --yes gunicorn3 libjs-jquery python3 python3-django python3-jinja2 python3-requests python3-tz python3-voluptuous python3-yaml python3-whitenoise && \
    apt-get clean

# Create the django project
RUN mkdir /app && \
    chgrp www-data /app && \
    chmod 775 /app
RUN django-admin startproject fedweb /app

# Add lavafed sources
ADD etc /app/etc
ADD lavafed /app/lavafed

# Setup lavafed application
ADD share/settings.py /app/fedweb/custom_settings.py
ADD share/urls.py /app/fedweb/urls.py
RUN echo "INSTALLED_APPS.append(\"lavafed\")" >> /app/fedweb/settings.py && \
    echo "from fedweb.custom_settings import *" >> /app/fedweb/settings.py

# Migrate and collect static files
WORKDIR /app/
RUN python3 manage.py migrate --noinput
RUN python3 manage.py collectstatic --noinput

ADD share/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
