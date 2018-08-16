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
import shutil
import yaml


def create_property(name):
    return property(
        lambda cls: cls._cache_get(name), lambda cls, val: cls._set(name, val)
    )


class DataClass:
    def __init__(self, base):
        self.base = pathlib.Path(base)
        self.base.mkdir(mode=0o755, parents=True, exist_ok=True)
        self._cache = {}

    def _cache_get(self, key):
        if key in self._cache:
            return self._cache[key]
        with contextlib.suppress(FileNotFoundError):
            value = (self.base / key).read_text(encoding="utf-8")
            self._cache[key] = value
            return value
        return None

    def _set(self, key, value):
        self._cache[key] = value
        (self.base / key).write_text(str(value), encoding="utf-8")


class Device(DataClass):
    def __init__(self, base):
        super().__init__(base)
        self.health = "Unknown"

    def __str__(self):
        return str(self.base)

    health = create_property("health")

    @property
    def name(self):
        return self.base.name

    def create_job(self, name, job_id):
        return Job(self.base / "jobs" / name, job_id)

    def jobs(self):
        return [Job(p) for p in sorted((self.base / "jobs").glob("*"))]


class Job(DataClass):
    def __init__(self, base, job_id=None, state=None):
        super().__init__(base)
        if job_id is not None:
            self.id = job_id
        if state is not None:
            self.state = state

    id = create_property("id")
    lab = create_property("lab")
    state = create_property("state")
    health = create_property("health")
    definition = create_property("definition.yaml")
    metadata = create_property("metadata.yaml")
    logs = create_property("logs.yaml")
    failure_comment = create_property("failure_comment")
    device = create_property("device")
    submit = create_property("submit")
    start = create_property("start")
    end = create_property("end")
    results = create_property("results.yaml")

    @property
    def device_type(self):
        if self.metadata:
            return yaml.safe_load(self.metadata)["device.type"]
        return None


class Lab:
    def __init__(self, base, name):
        self.base = pathlib.Path(base)
        self.base.mkdir(mode=0o755, parents=True, exist_ok=True)
        self.name = name

    def create_device(self, name):
        self.delete_device(name)
        return Device(self.base / "devices" / name)

    def create_slave(self, job_id):
        self.delete_slave()
        return Job(self.base / "slave", job_id)

    def delete_device(self, name):
        with contextlib.suppress(FileNotFoundError):
            shutil.rmtree(self.base / "devices" / name)

    def delete_slave(self):
        with contextlib.suppress(FileNotFoundError):
            shutil.rmtree(self.base / "slave")

    def device(self, name):
        path = self.base / "devices" / name
        if not path.exists():
            raise Exception("Unknown device %s" % name)
        return Device(path)

    def devices(self):
        return [Device(d) for d in sorted((self.base / "devices").glob("*"))]

    def slave(self):
        if (self.base / "slave").exists():
            return Job(self.base / "slave")
        return None


class DeviceType:
    def __init__(self, base, name):
        self.base = pathlib.Path(base)
        self.base.mkdir(mode=0o755, parents=True, exist_ok=True)
        self.name = name

    def __str__(self):
        return self.name

    def jobs(self):
        return [Job(self.base / p.name) for p in sorted(self.base.glob("*"))]


class Version:
    def __init__(self, base, version):
        self.base = pathlib.Path(base)
        self.base.mkdir(mode=0o755, parents=True, exist_ok=True)
        self.version = version

    def __str__(self):
        return self.version

    def create_dt_job(self, dt, job_id):
        return Job(self.base / "device-types" / dt / str(job_id), job_id)

    def create_slave_job(self, lab, job_id):
        return Job(self.base / "slaves" / lab, job_id)

    def device_types(self):
        base = self.base / "device-types"
        return [DeviceType(base / dt.name, dt.name) for dt in sorted(base.glob("*"))]


class DataDir:
    def __init__(self, base):
        self.base = pathlib.Path(base)
        self.base.mkdir(mode=0o755, parents=True, exist_ok=True)

    def __str__(self):
        return str(self.base)

    def lab(self, name):
        return Lab(self.base / "labs" / name, name)

    def labs(self):
        return [Lab(lab, lab.name) for lab in sorted((self.base / "labs").glob("*"))]

    def version(self, version):
        return Version(self.base / "versions" / version, version)

    def versions(self):
        base = self.base / "versions"
        return [
            Version(base / v.name, v.name) for v in sorted(base.glob("*"), reverse=True)
        ]
