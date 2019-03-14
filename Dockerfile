FROM debian:buster

LABEL maintainer="Rémi Duraffort <remi.duraffort@linaro.org>"

ENV DEBIAN_FRONTEND noninteractive


# Install dependencies
RUN apt-get update -q && \
    apt-get install --no-install-recommends --yes apache2 libapache2-mod-wsgi-py3 libjs-jquery python3 python3-django python3-jinja2 python3-requests python3-tz python3-voluptuous python3-yaml && \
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

# Activate the apache2 configuration and modules
ADD share/apache2.conf /etc/apache2/sites-enabled/lavafed.conf
RUN a2dissite 000-default && \
    a2enmod expires && \
    a2enmod headers

ADD share/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
