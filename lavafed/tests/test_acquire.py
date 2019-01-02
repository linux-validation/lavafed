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

import logging
import os
import pathlib
import time
import xmlrpc.client

from django.core.management import call_command
import pytest

from lavafed import constants, utils
from lavafed.models import Job


BASE_DIR = pathlib.Path(__file__).parent.parent.parent.absolute()
TEMPLATE_DIR = BASE_DIR / "etc" / "templates"


class RecordingProxyFactory:
    def __new__(self):
        class RecordingProxy:
            master = None
            lab = None

            def __init__(self, uri, allow_none, transport):
                if (
                    uri
                    == "https://lava_master_user:lava_master_token@federation.lavasoftware.org/lava/RPC2/"
                ):
                    self.data = self.master
                elif uri == "https://lava_lab_user:lava_lab_token@lava.test/RPC2":
                    self.data = self.lab
                else:
                    assert 0  # nosec - pytest
                self.request = []

            def __del__(self):
                assert self.request == []  # nosec - pytest

            def __call__(self, *args):
                request = ".".join(self.request)
                self.request = []
                data = self.data.pop(0)
                assert request == data["request"]  # nosec - pytest
                if data.get("approx", False):
                    for a, b in zip(data["args"], args):
                        assert a in b  # nosec - pytest
                else:
                    assert args == data["args"]  # nosec - pytest
                return data["ret"]

            def __getattr__(self, attr):
                self.request.append(attr)
                return self

        return RecordingProxy


@pytest.fixture
def setup(monkeypatch, tmpdir):
    data = """base_url: https://federation.lavasoftware.org/lava/
url: https://federation.lavasoftware.org/lava/RPC2/
username: lava_master_user
token: lava_master_token
master: tcp://federation.lavasoftware.org:6556
logs: tcp://federation.lavasoftware.org:6555
certificates:
  public: "pub-cert"
api:
  url: https://federation.lavasoftware.org/api/v0.1/jobs/
  token: api_token
"""
    (tmpdir / "master.yaml").write_text(data, encoding="utf-8")

    data = """url: https://lava.test/RPC2
username: lava_lab_user
token: lava_lab_token
arch: aarch64
slot:
  every: day
  starting: 01:00
  timezone: UTC
  duration: 3h
certificates:
  private: "lab_priv_cert"
  public: "lab_pub_cert"
devices:
- device-01
- device-02
"""
    tmpdir.mkdir("labs")
    (tmpdir / "labs").mkdir("lava.test")
    (tmpdir / "labs" / "lava.test" / "config.yaml").write_text(data, encoding="utf-8")
    (tmpdir / "labs" / "lava.test").mkdir("jobs")
    data = '{% extends "lava-slave.jinja2" %}'
    (tmpdir / "labs" / "lava.test" / "jobs" / "lava-slave.jinja2").write_text(
        data, encoding="utf-8"
    )
    (tmpdir / "labs" / "lava.test" / "jobs").mkdir("device-01")
    data = '{% extends "qemu.jinja2" %}'
    (tmpdir / "labs" / "lava.test" / "jobs" / "device-01" / "hc.jinja2").write_text(
        data, encoding="utf-8"
    )
    os.symlink(str(TEMPLATE_DIR), str(tmpdir / "templates"))
    monkeypatch.setattr(xmlrpc.client, "ServerProxy", RecordingProxyFactory())


@pytest.mark.django_db
def test_acquire(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: True)
    caplog.set_level(logging.DEBUG)

    # This should be tested in another test
    def fake_copy_device(device, master, lab, log):
        assert device.name == "device-01"  # nosec - pytest
        assert device.dt.name == "dt-01"  # nosec - pytest

    monkeypatch.setattr(utils, "copy_device", fake_copy_device)

    # This should be tested in another test
    def fake_wait_for_devices(proxy, log, devices, b):
        assert b is False  # nosec - pytest
        assert len(devices) == 1  # nosec - pytest
        assert devices[0].name == "device-01"  # nosec - pytest
        yield devices[0]

    monkeypatch.setattr(utils, "wait_for_devices", fake_wait_for_devices)
    monkeypatch.setattr(
        xmlrpc.client.ServerProxy,
        "master",
        [
            {"request": "system.version", "args": (), "ret": "2018.10.0032.g0f7a7ec8f"},
            {
                "request": "scheduler.workers.show",
                "args": ("lava.test",),
                "ret": {"state": "Offline"},
            },
            {
                "request": "scheduler.workers.show",
                "args": ("lava.test",),
                "ret": {"state": "Online"},
            },
            {
                "request": "scheduler.jobs.submit",
                "args": 'device_type: qemu\njob_name: "[lavafed 2018.10.0032.g0f7a7ec8f-master] qemu - health-check"',
                "ret": 42,
                "approx": True,
            },
            {
                "request": "scheduler.devices.show",
                "args": ("device-01@lava.test",),
                "ret": {"health": "Maintenance"},
            },
            {
                "request": "scheduler.devices.update",
                "args": (
                    "device-01@lava.test",
                    None,
                    None,
                    None,
                    None,
                    "UNKNOWN",
                    None,
                ),
                "ret": None,
            },
        ],
    )
    monkeypatch.setattr(
        xmlrpc.client.ServerProxy,
        "lab",
        [
            {"request": "system.version", "args": (), "ret": "2018.10.0032.g0f7a7ec8f"},
            {
                "request": "scheduler.jobs.submit",
                "args": ('job_name: "[lavafed 2018.10.0032.g0f7a7ec8f',),
                "ret": 1,
                "approx": True,
            },
            {
                "request": "scheduler.jobs.show",
                "args": (1,),
                "ret": {"state": "Running"},
            },
            {
                "request": "scheduler.devices.show",
                "args": ("device-01",),
                "ret": {"health": "Good", "device_type": "dt-01"},
            },
            {
                "request": "scheduler.devices.update",
                "args": ("device-01", None, None, None, None, "MAINTENANCE", None),
                "ret": None,
            },
            {
                "request": "scheduler.devices.show",
                "args": ("device-02",),
                "ret": {"health": "Maintenance"},
            },
        ],
    )
    call_command("acquire", "lava.test", "--config", tmpdir)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 10, "[INIT] * labs/lava.test/config.yaml"),
        ("lavafed", 20, "[INIT] Start xmlrpc proxies"),
        ("lavafed", 20, "[INIT] * master 2018.10.0032.g0f7a7ec8f"),
        ("lavafed", 20, "[INIT] * lab 2018.10.0032.g0f7a7ec8f"),
        ("lavafed", 20, "[lab] submit slave"),
        ("lavafed", 10, "-> id: 1"),
        ("lavafed", 20, "[lab] maintenance:"),
        ("lavafed", 20, "- device-01"),
        ("lavafed", 20, "- device-02"),
        ("lavafed", 30, "--> health is not good, skip (Maintenance)"),
        ("lavafed", 20, "[master] add in maintenance:"),
        ("lavafed", 20, "- device-01"),
        ("lavafed", 20, "[master] submit:"),
        ("lavafed", 20, "- device-01"),
        ("lavafed", 20, "--> hc.jinja2 (qemu - health-check)"),
        ("lavafed", 10, "---> 42"),
        ("lavafed", 20, "[lab] waiting for jobs to end:"),
        ("lavafed", 20, "--> [master] acquire 'device-01@lava.test'"),
    ]

    assert Job.objects.count() == 2  # nosec - pytest
    (j1, j2) = Job.objects.all()
    assert j1.name == "lava-slave"  # nosec - pytest
    assert j1.device.name == "lava-slave"  # nosec - pytest
    assert j1.version.version == "2018.10.0032.g0f7a7ec8f-master"  # nosec - pytest
    assert j1.get_arch_display() == "aarch64"  # nosec - pytest
    assert j1.get_type_display() == "SLAVE"  # nosec - pytest
    assert j1.get_health_display() == "Unknown"  # nosec - pytest
    assert j1.lava == 1  # nosec - pytest
    assert j2.name == "qemu - health-check"  # nosec - pytest
    assert j2.get_arch_display() == "aarch64"  # nosec - pytest
    assert j2.version.version == "2018.10.0032.g0f7a7ec8f-master"  # nosec - pytest
    assert j2.get_type_display() == "FED"  # nosec - pytest
    assert j2.get_health_display() == "Unknown"  # nosec - pytest
    assert j2.lava == 42  # nosec - pytest


@pytest.mark.django_db
def test_acquire_missing_master_cfg(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: True)
    caplog.set_level(logging.DEBUG)

    (tmpdir / "master.yaml").remove()
    call_command("acquire", "lava.test", "--config", tmpdir)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 40, "[INIT] => file does not exist"),
    ]


@pytest.mark.django_db
def test_acquire_invalid_master_cfg(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: True)
    caplog.set_level(logging.DEBUG)

    (tmpdir / "master.yaml").write_text("", encoding="utf-8")
    call_command("acquire", "lava.test", "--config", tmpdir)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 40, "expected a dictionary"),
        ("lavafed", 40, "[INIT] => invalid configuration"),
    ]


@pytest.mark.django_db
def test_acquire_missing_lab_cfg(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: True)
    caplog.set_level(logging.DEBUG)

    (tmpdir / "labs" / "lava.test" / "config.yaml").remove()
    call_command("acquire", "lava.test", "--config", tmpdir)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 10, "[INIT] * labs/lava.test/config.yaml"),
        ("lavafed", 40, "[INIT] => file does not exist"),
    ]


@pytest.mark.django_db
def test_acquire_invalid_lab_cfg(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: True)
    caplog.set_level(logging.DEBUG)

    (tmpdir / "labs" / "lava.test" / "config.yaml").write_text("", encoding="utf-8")
    call_command("acquire", "lava.test", "--config", tmpdir)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 10, "[INIT] * labs/lava.test/config.yaml"),
        ("lavafed", 40, "expected a dictionary"),
        ("lavafed", 40, "[INIT] => invalid configuration"),
    ]


@pytest.mark.django_db
def test_acquire_not_in_slot(caplog, monkeypatch, setup, tmpdir):
    monkeypatch.setattr(time, "sleep", lambda duration: None)
    monkeypatch.setattr(utils.Slot, "is_allowed", lambda self: False)
    caplog.set_level(logging.DEBUG)

    monkeypatch.setattr(
        xmlrpc.client.ServerProxy,
        "master",
        [{"request": "system.version", "args": (), "ret": "2018.10.0032.g0f7a7ec8f"}],
    )
    monkeypatch.setattr(
        xmlrpc.client.ServerProxy,
        "lab",
        [{"request": "system.version", "args": (), "ret": "2018.10.0032.g0f7a7ec8f"}],
    )

    call_command("acquire", "lava.test", "--config", tmpdir)
    print(caplog.record_tuples)
    assert caplog.record_tuples == [  # nosec - pytest
        ("lavafed", 20, "[INIT] Loading config '%s'" % tmpdir),
        ("lavafed", 10, "[INIT] * master.yaml"),
        ("lavafed", 10, "[INIT] * labs/lava.test/config.yaml"),
        ("lavafed", 20, "[INIT] Start xmlrpc proxies"),
        ("lavafed", 20, "[INIT] * master 2018.10.0032.g0f7a7ec8f"),
        ("lavafed", 20, "[INIT] * lab 2018.10.0032.g0f7a7ec8f"),
        ("lavafed", 20, "Not allowed to run now"),
    ]
