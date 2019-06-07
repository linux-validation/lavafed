.. _configuration:

Configuration
#############

In order to integrate a lab into the lavafed setup, both the remote lava lab server and the
lava lavafed server configurations would have to be updated.

Remote lab
==========

docker device
-------------

In order to start a testing lava-dispatcher on the lab dispatcher, a docker device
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

.. note:: if the current dispatcher is running inside a docker container,
    admins should bind `/var/run/docker.sock` to allow the dispatcher to start
    another container.

User and Group
--------------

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

Tokens
------

The admin should create two tokens for the lavafed user.

The first token will be used by lavafed scripts to submit jobs and update
devices health using the XMLRPC API.

The second token is used to hold the lavafed api token when submitting the
results. This token should have:

.. code-block:: yaml

    description: federation.lavasoftware.org
    secret: <ask lavafed admins>

lavafed lava server
===================

On the lavafed lava server, the lavafed admin should also make some modifications.

User and Group
--------------

The lavafed admin should create a user for the remote lab. This user should
have the rights to create device-types and devices and to submit jobs.

This is translating to the following permissions:

.. code-block:: text

    lava_scheduler_app | device | Can add device
    lava_scheduler_app | device | Can change device
    lava_scheduler_app | device type | Can add device type
    lava_scheduler_app | device type | Can change device type
    lava_scheduler_app | test job | Can add test job
    lava_scheduler_app | test job | Can cancel or resubmit test jobs

.. note:: for the remote lab user, it's adviced to append the name of the
    remote lab to the user. Something like `lavafed.remote.lab` would work.

Tokens
------

lavafed server
==============

On the lavafed server, the admin should create a new lab and token.

Lab
---

A new lab should be added in the `lab admin page
<https://federation.lavasoftware.org/admin/lavafed/lab/>`_.

.. code-block:: yaml

    name: validation.linaro.org
    url: https://validation.linaro.org/

Token
-----

A new token should be created in the `token admin page
<https://federation.lavasoftware.org/admin/lavafed/token/>`_.

.. code-block:: yaml

    token: <auto generated>
    description: lavafed token for linaro lab
    lab: validation.linaro.org


Configuration files
===================

master config
-------------

The lavafed master configuration in `etc/master.yaml` should look like:

.. code-block:: yaml

    # base job url of the web interface
    job_url: https://federation.lavasoftware.org/lava/scheduler/job/{id}

    # xmlrpc configuration
    # The user should be able to administrate devices and submit jobs
    url: https://federation.lavasoftware.org/lava/RPC2/
    username: lavafed
    token: "{{ lavafed-token@lava_server }}"

    # zmq urls to the lava-master and lava-slave
    master: tcp://federation.lavasoftware.org:6556
    logs: tcp://federation.lavasoftware.org:6555
    certificates:
      public: "{{ lava_master_zmq_public_certificate }}"

    # api configuration
    api:
      url: https://federation.lavasoftware.org/api/v0.1/jobs/
      token: federation.lavasoftware.org


lab config
----------

The lab configuration in `etc/labs/remote.lab/master.yaml` should look like:

.. code-block:: yaml

    # xmlrpc configuration
    # The user should be able to administrate devices
    url: https://{{ lava_remote_lab_dns }} /RPC2/
    job_url: https://{{ lava_remote_lab_dns }}/scheduler/job/{id}
    username: lavafed
    token: "{{ lava_remote_lab_lavafed_user_token_ }}"
    arch: amd64

    # Time slot
    slot:
      every: day
      starting: "09:00"
      timezone: UTC
      duration: 1h

    # zmq certificates
    certificates:
      private: "{{ lava_remote_lab_private_zmq_certificate }}"
      public: "{{ lava_remote_lab_prublic_zmq_certificate }}"

    # If needed, set the dispatcher configuration
    dispatcher:
      dispatcher_ip: "{{ dispatcher_ip }}"
      prefix: lavafed-

    # List of devices to borrow
    devices:
    - name: "{{ device_name }}"
