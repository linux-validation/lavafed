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

import yaml

from bottle import post, request, run, abort

from .constants import API_JOBS_POST
from .datadir import DataDir


# Constants
# TODO: should be configurable
data_dir = DataDir("data")


@post(API_JOBS_POST)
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


run(host="localhost", port=8080)
