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
import pathlib
import yaml

from bottle import get, post, put, request, run, abort

from .constants import URL_JOBS_POST, URL_SLAVES_LIST, URL_SLAVES_POST


# Constants
# TODO: should be configurable
data_dir = pathlib.Path("data")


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
    logs = request.json["log"]
    results = request.json["results"]

    # metadata
    job_type = metadata["job.type"]
    dt = metadata["device.type"]
    lab_name = metadata["lab.name"]
    slave_version = metadata["slave.version"]
    master_version = metadata["master.version"]

    # TODO: check slave_version and master_version are identical
    # TODO: check slave version announced by the job (first line) is identical
    # to the slave version

    # Create the directory structure
    base = data_dir / slave_version
    lab_dir = base / "labs" / lab_name
    lab_dir.mkdir(mode=0o755, parents=True, exist_ok=True)

    # job.type
    if job_type == "test":
        job_dir = base / "device-types" / dt / str(job_id)
    elif job_type == "slave":
        job_dir = lab_dir / "slaves" / str(job_id)
    else:
        abort(400, "Invalid job.type: '%s'" % job_type)
    job_dir.mkdir(mode=0o755, parents=True, exist_ok=True)

    # Dump job data
    (job_dir / "id").write_text(str(job_id), encoding="utf-8")
    (job_dir / "lab").write_text(lab_name, encoding="utf-8")
    (job_dir / "definition.yaml").write_text(raw_definition, encoding="utf-8")
    (job_dir / "metadata.yaml").write_text(metadata_yaml, encoding="utf-8")
    (job_dir / "logs.yaml").write_text(logs, encoding="utf-8")
    (job_dir / "health").write_text(request.json["health_string"], encoding="utf-8")
    if request.json["failure_comment"]:
        (job_dir / "failure_comment").write(
            request.json["failure_comment"], encoding="utf-8"
        )
    timing = {
        "submit": request.json["submit_time"],
        "start": request.json["start_time"],
        "end": request.json["end_time"],
    }
    timing_yaml = yaml.dump(timing, default_flow_style=False)
    (job_dir / "timing.yaml").write_text(timing_yaml, encoding="utf-8")
    (job_dir / "device").write_text(request.json["actual_device_id"], encoding="utf-8")

    # Dump the results
    res_dir = job_dir / "results"
    res_dir.mkdir(mode=0o755, exist_ok=False)
    for k in results:
        res_yaml = yaml.safe_dump(yaml.safe_load(results[k]), default_flow_style=False)
        (res_dir / ("%s.yaml" % k)).write_text(res_yaml, encoding="utf-8")

    # Handle symlinks
    if job_type == "test":
        (lab_dir / "jobs").mkdir(mode=0o755, exist_ok=True)
        # TODO: find a better way than manual relative path
        (lab_dir / "jobs" / str(job_id)).symlink_to(
            "../../../device-types/%s/%s" % (dt, job_id)
        )
    elif job_type == "slave":
        with contextlib.suppress(FileNotFoundError):
            (lab_dir / "slave.id").unlink()

    return "ok"


@get(URL_SLAVES_LIST)
def labs_jobs_slaves_list(lab):
    slaves = {}
    # TODO: check that this is always under data_dir
    for slave in data_dir.glob("*/labs/%s/slave.id" % lab):
        job_id = slave.read_text(encoding="utf-8")
        version = slave.parts[-4]
        slaves[version] = job_id
    return slaves


@post(URL_SLAVES_POST)
def labs_jobs_slaves_add(lab):
    """
    Add a new slave job for the given lab
    data: a dict with "version" and "job_id" keys
    """
    # TODO: check Authorization vs lab
    version = request.POST["version"]
    job_id = request.POST["job_id"]

    # TODO: check that this is always under data_dir
    path = data_dir / version / "labs" / lab / "slaves" / str(job_id)
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    (path / "id").write_text(job_id, encoding="utf-8")
    slave_id = data_dir / version / "labs" / lab / "slave.id"
    with contextlib.suppress(FileNotFoundError):
        slave_id.unlink()
    slave_id.symlink_to("slaves/%s/id" % job_id)

    return ""


run(host="localhost", port=8080)
