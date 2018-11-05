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


from voluptuous import Any, MultipleInvalid, Schema


def lab_schema():
    every = Any(
        "day",
        "weekday",
        "weekend",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    )

    return Schema(
        {
            "url": str,
            "username": str,
            "token": str,
            "arch": Any("aarch64", "amd64"),
            # TODO: improve starting and duration parsing
            "slot": Schema(
                {"every": every, "starting": str, "timezone": str, "duration": str}
            ),
            "certificates": Schema({"public": str, "private": str}),
            "dispatcher": dict,
            "devices": Schema([str]),
        }
    )


def master_schema():
    return Schema(
        {
            "base_url": str,
            "url": str,
            "username": str,
            "token": str,
            "master": str,
            "logs": str,
            "certificates": Schema({"public": str}),
            "api": Schema({"url": str, "token": str}),
        }
    )
