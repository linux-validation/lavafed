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

from datetime import datetime
import jinja2
import pathlib
import pytest
import pytz
import xmlrpc.client
import yaml

from django.utils import timezone

from lavafed.utils import build_docker_version, Slot, suppress404


def test_slot_every_day(monkeypatch):
    # Test each day of the week (2018/11/5 is a Monday)
    for day in Slot.DAYS:
        monkeypatch.setattr(
            timezone,
            "now",
            lambda: datetime(2018, 11, 5 + Slot.DAYS[day], 1, 5).replace(
                tzinfo=pytz.utc
            ),
        )
        s = Slot(
            {"every": day, "starting": "1:00", "timezone": "UTC", "duration": "2h25m"}
        )
        assert s.is_allowed()  # nosec - pytest
        for i in range(1, 7):
            monkeypatch.setattr(
                timezone,
                "now",
                lambda: datetime(2018, 11, 5 + Slot.DAYS[day] + i, 1, 5).replace(
                    tzinfo=pytz.utc
                ),
            )
            assert not s.is_allowed()  # nosec - pytest


def test_slot_everyday(monkeypatch):
    s = Slot(
        {"every": "day", "starting": "1:00", "timezone": "UTC", "duration": "2h25m"}
    )
    for day in Slot.DAYS:
        for i in range(0, 7):
            monkeypatch.setattr(
                timezone,
                "now",
                lambda: datetime(2018, 11, 5 + Slot.DAYS[day] + i, 1, 5).replace(
                    tzinfo=pytz.utc
                ),
            )
            assert s.is_allowed()  # nosec - pytest


def test_slot_every_weekday(monkeypatch):
    s = Slot(
        {"every": "weekday", "starting": "1:00", "timezone": "UTC", "duration": "2h25m"}
    )
    for i in range(0, 5):
        monkeypatch.setattr(
            timezone,
            "now",
            lambda: datetime(2018, 11, 5 + i, 1, 5).replace(tzinfo=pytz.utc),
        )
        assert s.is_allowed()  # nosec - pytest
    for i in range(5, 7):
        monkeypatch.setattr(
            timezone,
            "now",
            lambda: datetime(2018, 11, 5 + i, 1, 5).replace(tzinfo=pytz.utc),
        )
        assert not s.is_allowed()  # nosec - pytest


def test_slot_every_weekend(monkeypatch):
    s = Slot(
        {"every": "weekend", "starting": "1:00", "timezone": "UTC", "duration": "2h25m"}
    )
    for i in range(0, 5):
        monkeypatch.setattr(
            timezone,
            "now",
            lambda: datetime(2018, 11, 5 + i, 1, 5).replace(tzinfo=pytz.utc),
        )
        assert not s.is_allowed()  # nosec - pytest
    for i in range(5, 7):
        monkeypatch.setattr(
            timezone,
            "now",
            lambda: datetime(2018, 11, 5 + i, 1, 5).replace(tzinfo=pytz.utc),
        )
        assert s.is_allowed()  # nosec - pytest


def test_remaining_time(monkeypatch):
    # On a Monday
    monkeypatch.setattr(
        timezone, "now", lambda: datetime(2018, 11, 5, 1, 5).replace(tzinfo=pytz.utc)
    )
    s = Slot(
        {"every": "monday", "starting": "1:00", "timezone": "UTC", "duration": "2h25m"}
    )
    assert s.is_allowed()  # nosec - pytest
    assert s.remaining_time() == 2 * 3600 + 25 * 60 - 5 * 60  # nosec - pytest

    # On a Monday with a different timezone (one hour ahead)
    s = Slot(
        {
            "every": "monday",
            "starting": "1:00",
            "timezone": "Europe/Paris",
            "duration": "2h25m",
        }
    )
    assert s.is_allowed()  # nosec - pytest
    assert s.remaining_time() == 1 * 3600 + 25 * 60 - 5 * 60  # nosec - pytest

    # Les than 1h
    s = Slot(
        {
            "every": "monday",
            "starting": "00:00",
            "timezone": "Europe/Paris",
            "duration": "2h25m",
        }
    )
    assert s.is_allowed()  # nosec - pytest
    assert s.remaining_time() == 25 * 60 - 5 * 60  # nosec - pytest

    # time is over
    s = Slot(
        {
            "every": "monday",
            "starting": "00:00",
            "timezone": "Europe/Paris",
            "duration": "25m",
        }
    )
    assert not s.is_allowed()  # nosec - pytest
    assert s.remaining_time() == 0  # nosec - pytest

    # next Monday
    monkeypatch.setattr(
        timezone, "now", lambda: datetime(2018, 11, 12, 1, 5).replace(tzinfo=pytz.utc)
    )
    s = Slot(
        {
            "every": "monday",
            "starting": "1:00",
            "timezone": "Europe/Paris",
            "duration": "2h25m",
        }
    )
    assert s.is_allowed()  # nosec - pytest
    assert s.remaining_time() == 1 * 3600 + 25 * 60 - 5 * 60  # nosec - pytest


def test_build_docker_version():
    assert (  # nosec - pytest
        build_docker_version("2018.10.42.g8e7c50edb+stretch")
        == "2018.10.42.g8e7c50edb-master"
    )
    assert (  # nosec - pytest
        build_docker_version("2018.10.42.g8e7c50edb+buster")
        == "2018.10.42.g8e7c50edb-master"
    )
    assert build_docker_version("2018.10+stretch") == "2018.10"  # nosec - pytest
    assert build_docker_version("2018.10+buster") == "2018.10"  # nosec - pytest
    assert build_docker_version("2018.10") == "2018.10"  # nosec - pytest
    with pytest.raises(Exception):
        assert build_docker_version("2018")  # nosec - pytest


def test_suppress():
    with suppress404(None):
        raise xmlrpc.client.Fault(404, "something")
    with pytest.raises(xmlrpc.client.Fault):
        with suppress404(None):
            raise xmlrpc.client.Fault(500, "something")
