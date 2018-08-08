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

import json
import yaml

from bottle import delete, get, post, request, response, run, abort

from .constants import URL_DEVICE, URL_DEVICES, URL_JOBS_POST, URL_SLAVE
from .datadir import DataDir


# Constants
# TODO: should be configurable
data_dir = DataDir("data")


@post(URL_JOBS_POST)
def jobs():
    # TODO: check Authorization vs lab
    token = request.headers.get("Authorization")
    content_type = request.headers.get("Content-Type")
    if content_type != "application/json":
        abort(400, "Content should be json encoded")

    # Dump the job
    job_id = request.json["id"]
    raw_definition = request.json["definition"]
    definition = yaml.safe_load(raw_definition)
    metadata = definition["metadata"]
    metadata_yaml = yaml.dump(metadata, default_flow_style=False)
    logs = request.json.get("log", "")
    results = request.json["results"]

    # metadata
    job_type = metadata["job.type"]
    dt = metadata["device.type"]
    lab = metadata["lab.name"]
    slave_version = metadata["slave.version"]
    master_version = metadata["master.version"]

    # TODO: check slave_version and master_version are identical
    # TODO: check slave version announced by the job (first line) is identical
    # to the slave version

    # Create the right directory structure
    if job_type == "test":
        job = data_dir.version(slave_version).create_dt_job(dt, job_id)
    elif job_type == "slave":
        job = data_dir.version(slave_version).create_slave_job(lab, job_id)
    else:
        abort(400, "Invalid job.type: '%s'" % job_type)

    job.id = job_id
    job.lab = lab
    job.state = request.json["state_string"]
    job.health = request.json["health_string"]
    job.definition = raw_definition
    job.metadata = metadata_yaml
    if logs:
        job.logs = logs
    if request.json["failure_comment"]:
        job.failure_comment = request.json["failure_comment"]
    job.device = request.json["actual_device_id"]
    job.submit = request.json["submit_time"]
    job.start = request.json["start_time"]
    job.end = request.json["end_time"]
    job.results = yaml.safe_dump(results)
    return ""


@delete(URL_DEVICE)
def labs_devices_delete(name, device):
    """
    Remove the corresponding device from the lab
    """
    data_dir.lab(name).delete_device(device)
    return ""


@get(URL_DEVICES)
def labs_devices_get(name):
    devices = data_dir.lab(name).devices()
    ret = []
    for d in devices:
        ret.append({"name": d.name, "health": d.health})
    response.content_type = "application/json"
    return json.dumps(ret)


@post(URL_DEVICES)
def labs_devices_post(name):
    """
    Add a new device for the corresponding lab
    data: ["name": <device_name>, "health": <device_health]
    """
    # TODO: check Authorization vs lab
    device_name = request.POST["name"]
    health = request.POST["health"]
    device = data_dir.lab(name).create_device(device_name)
    device.health = health
    return ""


@delete(URL_SLAVE)
def labs_slave_delete(name):
    # TODO: check Authorization vs lab
    data_dir.lab(name).delete_slave()
    return ""


@get(URL_SLAVE)
def labs_slave_get(name):
    slave = data_dir.lab(name).slave()
    if slave is None or slave.id is None:
        return {}
    return {"id": slave.id, "health": slave.health, "state": slave.state}


@post(URL_SLAVE)
def labs_slave_post(name):
    """
    Add a new slave job for the given lab
    data: {"id": <id>}
    """
    # TODO: check Authorization vs lab
    job_id = request.POST["id"]
    data_dir.lab(name).create_slave(job_id)
    return ""


run(host="localhost", port=8080)
