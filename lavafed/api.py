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

import pathlib
import yaml

from bottle import post, request, route, run


@post("/api/v0.1/jobs/")
def jobs():
    # TODO: check user token vs lab.name
    token = request.headers.get("Authorization")
    # TODO: check it's application/json
    content_type = request.headers.get("Content-Type")

    # Dump the job
    job_id = request.json["id"]
    raw_definition = request.json["definition"]
    definition = yaml.load(raw_definition)
    metadata = definition["metadata"]
    logs = request.json["log"]
    results = request.json["results"]

    # metadata
    dt = metadata["device.type"]
    lab_name = metadata["lab.name"]
    master_name = metadata["master.name"]
    slave_version = metadata["slave.version"]
    master_version = metadata["master.version"]

    # TODO: check slave_version and master_version are identical
    # TODO: check slave version announced by the job (first line) is identical
    # to the slave version

    # TODO: make this configurable
    base = pathlib.Path("output") / master_name / slave_version
    dt_dir = base / "device-types" / dt
    lab_dir = base / "labs" / lab_name
    dt_dir.mkdir(mode=0o755, parents=True, exist_ok=True)
    lab_dir.mkdir(mode=0o755, parents=True, exist_ok=True)

    job_dir = dt_dir / ("%s-%s" % (lab_name, job_id))
    # TODO: what if it already exists?
    job_dir.mkdir(mode=0o755, exist_ok=False)

    with (job_dir / "definition.yaml").open("w", encoding="utf-8") as f_out:
        f_out.write(raw_definition)
    with (job_dir / "metadata.yaml").open("w", encoding="utf-8") as f_out:
        f_out.write(yaml.dump(metadata, default_flow_style=False))
    with (job_dir / "logs.yaml").open("w", encoding="utf-8") as f_out:
        f_out.write(logs)
    with (job_dir / "health").open("w", encoding="utf-8") as f_out:
        f_out.write(request.json["health_string"])
    if request.json["failure_comment"]:
        with (job_dir / "failure_comment").open("w", encoding="utf-8") as f_out:
            f_out.write(request.json["failure_comment"])
    with (job_dir / "timing.yaml").open("w", encoding="utf-8") as f_out:
        timing = {
            "submit": request.json["submit_time"],
            "start": request.json["start_time"],
            "end": request.json["end_time"],
        }
        f_out.write(yaml.dump(timing, default_flow_style=False))
    with (job_dir / "device").open("w", encoding="utf-8") as f_out:
        f_out.write(request.json["actual_device_id"])

    # Dump the results
    res_dir = job_dir / "results"
    res_dir.mkdir(mode=0o755, exist_ok=False)
    for k in results:
        with (res_dir / ("%s.yaml" % k)).open("w", encoding="utf-8") as f_out:
            f_out.write(yaml.dump(yaml.load(results[k]), default_flow_style=False))

    return "ok"


run(host="localhost", port=8080)
