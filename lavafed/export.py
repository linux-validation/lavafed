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
import re

from .constants import VERSION_RE, LOG
from .datadir import DataDir
from .utils import render_template


def extract_commit_hash(version):
    pattern = re.compile(VERSION_RE)
    return pattern.match(str(version)).groupdict()["hash"]


def export(options, path, template, context):
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    data = render_template(
        options.templates / "html" / template, options.templates / "html", **context
    )
    (path / "index.html").write_text(data)


def export_index(options, html):
    export(options, html, "index.html", {"path_to_root": "."})


def export_labs(options, html, labs):
    path = html / "labs"
    context = {"labs": labs, "path_to_root": ".."}
    export(options, path, "labs.html", context)


def export_device_types(options, html, dts):
    path = html / "device-types"
    context = {"dts": dts, "path_to_root": ".."}
    export(options, path, "device-types.html", context)


def export_versions(options, html, versions):
    path = html / "versions"
    context = {"versions": versions, "path_to_root": ".."}
    export(options, path, "versions.html", context)


def export_version(options, html, version, types):
    import anybadge

    path = html / "versions" / str(version)
    context = {
        "version": version,
        "hash": extract_commit_hash(version),
        "types": types,
        "path_to_root": "../..",
    }
    export(options, path, "version.html", context)

    # Build a badge for the current version
    complete = sum((types[dt]["complete"] for dt in types))
    incomplete = sum((types[dt]["incomplete"] for dt in types))
    canceled = sum((types[dt]["canceled"] for dt in types))
    total = complete + incomplete + canceled
    success_rate = complete / total * 100

    thresholds = {60: "red", 70: "orange", 80: "yellow", 90: "green"}
    badge = anybadge.Badge(
        version.version, success_rate, thresholds=thresholds, value_format="%02d%%"
    )
    badge.write_badge(str(path / "badge.svg"), overwrite=True)


def export_device_type(options, master_config, html, version, dt, jobs):
    path = html / "versions" / str(version) / str(dt)
    context = {
        "base_url": master_config["base_url"],
        "dt": dt,
        "jobs": jobs,
        "version": version,
        "path_to_root": "../../..",
    }
    export(options, path, "device-type.html", context)


def export_job(_, html, version, dt, job):
    path = html / "versions" / str(version) / str(dt) / "jobs" / str(job.id)
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    if job.logs is not None:
        (path / "logs.yaml").write_text(job.logs)


def handle(options, master_config):
    LOG.info("Export")
    base = DataDir(options.data)
    html = pathlib.Path(options.output)
    html.mkdir(mode=0o755, parents=True, exist_ok=True)

    LOG.info("Listing versions in '%s'", str(base))
    versions = {}
    labs = {}
    device_types = {}
    for version in base.versions():
        LOG.info("- %s", version)
        types = {}
        for dt in version.device_types():
            LOG.info("--> %s", dt)
            # Build the device-type page
            jobs = dt.jobs()
            LOG.info("---> %s jobs", len(jobs))
            for job in jobs:
                # Collect the labs
                labs.setdefault(
                    job.lab, {"devices": set(), "jobs": 0, "versions": set()}
                )
                labs[job.lab]["devices"].add(job.device)
                labs[job.lab]["jobs"] += 1
                labs[job.lab]["versions"].add(version)
                export_job(options, html, version, dt, job)
            export_device_type(options, master_config, html, version, dt, jobs)

            # aggregate for the device-type
            complete = [j for j in jobs if j.health == "Complete"]
            incomplete = [j for j in jobs if j.health == "Incomplete"]
            canceled = [j for j in jobs if j.health == "Canceled"]
            LOG.debug("----> %s/%s/%s", len(complete), len(incomplete), len(canceled))
            types[dt] = {
                "complete": len(complete),
                "incomplete": len(incomplete),
                "canceled": len(canceled),
            }
            device_types.setdefault(
                str(dt),
                {
                    "labs": set(),
                    "complete": 0,
                    "incomplete": 0,
                    "canceled": 0,
                    "versions": set(),
                },
            )
            device_types[str(dt)]["labs"].update([j.lab for j in jobs])
            device_types[str(dt)]["complete"] += len(complete)
            device_types[str(dt)]["incomplete"] += len(incomplete)
            device_types[str(dt)]["canceled"] += len(canceled)
            device_types[str(dt)]["versions"].add(version)

        # Build the version page
        export_version(options, html, version, types)
        # aggregate for the version
        versions[version] = {
            "hash": extract_commit_hash(version),
            "complete": sum((types[dt]["complete"] for dt in types)),
            "incomplete": sum((types[dt]["incomplete"] for dt in types)),
            "canceled": sum((types[dt]["canceled"] for dt in types)),
            "device_types": len(types),
        }

    # Build the versions page
    export_versions(options, html, versions)
    export_labs(options, html, labs)
    export_device_types(options, html, device_types)
    # Build the base page
    export_index(options, html)
