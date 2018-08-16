# -*- coding: utf-8 -*-
# vim: set ts=4

# Copyright 2018 Rémi Duraffort
# This file is part of lavafed.
#
# lavafed is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# lavafed is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with lavafed.  If not, see <http://www.gnu.org/licenses/>

import contextlib
import time
import xmlrpc.client
import yaml

from .constants import API_JOBS_POST, DEVICE_FORMAT, LOG
from .datadir import DataDir
from .utils import (
    build_docker_version,
    build_proxy,
    copy_device,
    render_template,
    suppress404,
    wait_for_devices,
)


def submit_slave(options, master_config, lab_config, docker_version, base_ctx, lab):
    # check that a slave is not already running for this version
    slave = DataDir(options.data).lab(options.lab).slave()

    if slave is not None:
        # TODO: check that the job is still running and able to connect
        LOG.info("[lab] slave job already running")
        LOG.debug("-> version: %s", docker_version)
        LOG.debug("-> id: %s", slave.id)
        return slave.id

    # Start the test job slave on the remote lab
    LOG.info("[lab] submit slave job")
    LOG.debug("-> version: %s", docker_version)
    context = {
        "job_name": "lava-slave",
        "job_timeout": "2000",  # TODO: configurable
        "timeout": "1800",  # TODO: should be computed
        "docker_version": docker_version,
        "slave_public_key": lab_config["certificates"]["public"],
        "slave_private_key": lab_config["certificates"]["private"],
        "master_public_key": master_config["certificates"]["public"],
        "master_url": master_config["master"],
        "logs_url": master_config["logs"],
    }
    job_def = render_template(
        options.config / "labs" / options.lab / "lava-slave.jinja2",
        options.templates / "jobs",
        **base_ctx,
        **context
    )
    job_id = lab.scheduler.jobs.submit(job_def)
    LOG.debug("-> id: %s", job_id)

    # Store the job_id
    DataDir(options.data).lab(options.lab).create_slave(job_id)
    return job_id


def handle(options, master_config, lab_config):
    # TODO: add a timeout
    # TODO: what about Ctrl+C
    LOG.info("Acquire '%s'", options.lab)
    master = build_proxy(master_config)
    lab = build_proxy(lab_config)
    master_version = master.system.version()
    LOG.debug("[master] version: %s", master_version)
    LOG.debug("[lab] version: %s", lab.system.version())
    docker_version = build_docker_version(master_version)

    base_ctx = {
        "lab_name": options.lab,
        "master_version": master_version,
        "slave_version": docker_version,
        "api_url": master_config["api"]["url"] + API_JOBS_POST,
        "api_token": master_config["api"]["token"],
    }

    # Submit the slave job if needed
    job_id = submit_slave(
        options, master_config, lab_config, docker_version, base_ctx, lab
    )

    # Wait for the slave to be online!
    while True:
        with contextlib.suppress(xmlrpc.client.Fault):
            ret = master.scheduler.workers.show(options.lab)
            # TODO: check that ret["last_ping"] is < 20s
            if ret["state"] == "Online":
                break
        with contextlib.suppress(xmlrpc.client.Fault):
            # Check that the job is running
            ret = lab.scheduler.jobs.show(job_id)
            if ret["state"] == "Finished":
                LOG.error("--> slave was not able to connect")
                return 1
        time.sleep(15)

    # Add the slave configuration
    if "dispatcher" in lab_config:
        config = yaml.safe_dump(lab_config["dispatcher"])
        LOG.info("[lab] Setting dispatcher configuration")
        LOG.debug("-> %s", config)
        master.scheduler.workers.set_config(options.lab, config)

    LOG.info("[lab] maintenance:")
    # List devices that where already added
    already_added = [d.name for d in DataDir(options.data).lab(options.lab).devices()]

    for device in lab_config["devices"]:
        if device in already_added:
            LOG.info("- %s [already done]", device)
            continue
        LOG.info("- %s", device)
        health = lab.scheduler.devices.show(device)["health"]
        if health not in ["Good", "Unknown"]:
            # TODO: send a mail to admins?
            LOG.warning("--> health is not good, skip")
            continue
        with suppress404():
            lab.scheduler.devices.update(
                device, None, None, None, None, "MAINTENANCE", None
            )
            devices.append(device)
            # Record the device health
            DataDir(options.data).lab(options.lab).create_device(device).health = health

    LOG.info("[master] add in maintenance:")
    # Use the devices list from the DataDir
    devices = [d.name for d in DataDir(options.data).lab(options.lab).devices()]
    for device in devices:
        LOG.info("- %s", device)
        copy_device(device, master, lab, options.lab)

    LOG.info("[master] submit:")
    lab_dir = options.config / "labs" / options.lab
    for device in devices:
        LOG.info("- %s", device)
        jobs = (lab_dir / "jobs" / device).glob("*.jinja2")
        already_submitted = [
            j.base.name
            for j in DataDir(options.data).lab(options.lab).device(device).jobs()
        ]
        for job in sorted(jobs):
            LOG.info("--> %s", job.name)
            if job.name in already_submitted:
                LOG.info("---> already submitted")
                continue
            context = {"tags": [options.lab]}
            job_def = render_template(
                job, options.templates / "jobs", **base_ctx, **context
            )
            job_id = master.scheduler.jobs.submit(job_def)
            LOG.debug("---> %s", job_id)
            # record the job
            DataDir(options.data).lab(options.lab).device(device).create_job(
                job.name, job_id
            )

    LOG.info("[lab] waiting for jobs to end:")
    lab_devices = [DEVICE_FORMAT % (d, options.lab) for d in devices]
    for device in wait_for_devices(lab, zip(devices, lab_devices), False):
        LOG.info("--> [master] acquire '%s'", device)
        if master.scheduler.devices.show(device)["health"] == "Maintenance":
            master.scheduler.devices.update(
                device, None, None, None, None, "UNKNOWN", None
            )

    return 0
