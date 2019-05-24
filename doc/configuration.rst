.. _configuration:

Configuration
#############

In order to lend some boards to lavafed, admins should update the current lab
configuration.


docker device
=============

In order to start a lava-dispatcher on the lab dispatcher, a docker device
should be available in your lab.

You can add and configure a docker device for lavafed with:

.. code-block:: shell

    lava-server manage device-types add docker
    lava-server manage devices add --device-type docker --worker <worker> docker-01

The device dictionary for the docker device should be based on the following
one:

.. code-block:: jinja

    {% extends 'docker.jinja2' %}
    
    {% set docker_cpus = '2' %}
    {% set docker_memory = '1024M' %}
    {% set docker_devices = ["/dev/kvm:/dev/kvm"] %}
    {% set docker_volumes = [
            "/var/lib/lava/dispatcher/tmp:/var/lib/lava/dispatcher/tmp",
            "/boot:/boot",
            "/lib/modules:/lib/modules"] %}

Depending on the number of devices, `docker_cpus` and `docker_memory` should be
updated. As a rule of thumb:

.. code-block:: text

    docker_cpus = number of devices + 1
    docker_memory = (number of devices + 1 )* 512M

user and group
==============

lavafed will need a user, part of the `lavafed` group, with the rights to:

* submit jobs to docker device-types
* update the state of the devices to lend

This is translating to the following permissions:

.. code-block:: text

    lava_scheduler_app | device | Can change device
    lava_scheduler_app | test job | Can add test job
    lava_scheduler_app | test job | Can cancel or resubmit test jobs

lavafed does not need the password of this user, only a valid token to connect
to the XML-RPC api.

tokens
======

The admin should create two tokens for the lavafed user.

The first token will be used by lavafed scripts to submit jobs and update
devices health.

The second token is used to hold the lavafed api token when submitting the
results. This token should have:

.. code-block:: yaml

    description: federation.lavasoftware.org
    secret: <ask lavafed admins>
