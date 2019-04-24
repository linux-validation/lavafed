.. _installation:

Installation
############

Docker
======

A docker container is provided at **hub.lavasoftware.org/lava/lavafed**

.. code-block:: shell

    docker container run --name lavafed-web -d \
      --restart always \
      -p 9001:80 \
      -v "/home/lavafed/db.sqlite3:/app/db.sqlite3" \
      -v "/home/lavafed/etc/labs/:/app/etc/labs/" \
      -v "/home/lavafed/etc/master.yaml:/app/etc/master.yaml" \
      "hub.lavasoftware.org/lava/lavafed:latest"

Development versions
=====================

It's also possible to use lavafed directly from the sources:

.. code-block:: shell

    git clone https://git.lavasoftware.org/lava/lavafed.git
    cd lavafed
    virtualenv -p python3 venv
    source venv/bin/activate
    python3 -m pip install -r requirements.txt
    django-admin startproject fedweb .
    cp share/urls.py fedweb/urls.py
    cp share/settings.py fedweb/custom_settings.py
    echo "INSTALLED_APPS.append(\"lavafed\")" >> fedweb/settings.py
    echo "from fedweb.custom_settings import *" >> fedweb/settings.py
    python3 manage.py migrate
    DEBUG=1 python3 manage.py runserver

Visit http://127.0.0.1:8000/ to browse your development environment.
