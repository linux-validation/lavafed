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
import re
import yaml

from .constants import VERSION_RE, LOG
from .utils import render_template


class Job(object):
    def __init__(self, base):
        self.base = base
        self._id = 0
        self._lab = ""
        self._health = ""

    def __str__(self):
        return str(self.id)

    @property
    def id(self):
        if not self._id:
            with contextlib.suppress(FileNotFoundError):
                self._id = (self.base / "id").read_text(encoding="utf-8")
        return self._id

    @property
    def lab(self):
        if not self._lab:
            with contextlib.suppress(FileNotFoundError):
                self._lab = (self.base / "lab").read_text(encoding="utf-8")
        return self._lab

    @property
    def logs(self):
        with contextlib.suppress(FileNotFoundError):
            return (self.base / "logs.yaml").read_text(encoding="utf-8")
        return ""

    @property
    def health(self):
        if not self._health:
            with contextlib.suppress(FileNotFoundError):
                self._health = (self.base / "health").read_text(encoding="utf-8")
        return self._health


def extract_commit_hash(version):
    pattern = re.compile(VERSION_RE)
    return pattern.match(version).groupdict()["hash"]


def list_device_types(base):
    return sorted([d.name for d in base.glob("*") if d.is_dir()])


def list_jobs(base):
    return [Job(d) for d in sorted(base.glob("*")) if d.is_dir()]


def list_versions(base):
    pattern = re.compile(VERSION_RE)
    versions = []
    for v in sorted(base.glob("*"), reverse=True):
        if not v.is_dir():
            continue
        if not pattern.match(v.name):
            continue
        versions.append(v.name)
    return versions


def export_device_type(options, master_config, html, version, dt, jobs):
    context = {
        "base_url": master_config["base_url"],
        "dt": dt,
        "jobs": jobs,
        "version": version,
    }
    data = render_template(
        options.templates / "html" / "device-type.html",
        options.templates / "html",
        **context
    )
    path = html / version / dt
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    (path / "index.html").write_text(data, encoding="utf-8")


def export_version(options, html, version, types):
    context = {"version": version, "hash": extract_commit_hash(version), "types": types}
    data = render_template(
        options.templates / "html" / "version.html",
        options.templates / "html",
        **context
    )
    path = html / version
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    (path / "index.html").write_text(data)


def export_index(options, html, versions):
    context = {"versions": versions}
    data = render_template(
        options.templates / "html" / "index.html", options.templates / "html", **context
    )
    (html / "index.html").write_text(data)


def export_job(options, html, version, dt, job):
    path = html / version / dt / "jobs" / str(job.id)
    path.mkdir(mode=0o755, parents=True, exist_ok=True)
    (path / "logs.yaml").write_text(job.logs)


def handle(options, master_config):
    LOG.info("Export '%s'", options.master)
    base = pathlib.Path(options.data) / options.master
    html = pathlib.Path(options.output) / options.master
    html.mkdir(mode=0o755, parents=True, exist_ok=True)

    LOG.info("Listing versions in %s", base)
    versions = {}
    for version in list_versions(base):
        LOG.info("- %s", version)
        types = {}
        for dt in list_device_types(base / version / "device-types"):
            LOG.info("--> %s", dt)
            # Build the device-type page
            jobs = list_jobs(base / version / "device-types" / dt)
            LOG.info("---> %s jobs", len(jobs))
            for job in jobs:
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

        # Build the version page
        export_version(options, html, version, types)
        # aggregate for the version
        versions[version] = {
            "hash": extract_commit_hash(version),
            "complete": sum([types[dt]["complete"] for dt in types]),
            "incomplete": sum([types[dt]["incomplete"] for dt in types]),
            "canceled": sum([types[dt]["canceled"] for dt in types]),
            "device_types": len(types),
        }

    # Build the base page
    export_index(options, html, versions)
