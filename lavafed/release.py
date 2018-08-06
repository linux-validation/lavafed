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

import requests

from .constants import API_SLAVES_LIST, DEVICE_FORMAT, LOG
from .utils import build_proxy, suppress404, wait_for_devices


def cancel_slaves(options, master_config, lab):
    LOG.info("[lab] canceling slaves")
    data = requests.get(
        master_config["api"]["url"] + API_SLAVES_LIST % options.lab,
        headers={"Authorization": master_config["api"]["token"]},
    ).json()

    for v in data:
        LOG.info("- %s: %s", v, data[v])
        with suppress404():
            lab.scheduler.jobs.cancel(data[v])


def handle(options, master_config, lab_config):
    LOG.info("Release '%s'", options.lab)
    master = build_proxy(master_config)
    lab = build_proxy(lab_config)
    LOG.debug("[master] version: %s", master.system.version())
    LOG.debug("[lab] version: %s", lab.system.version())

    LOG.info("[master] release devices:")
    devices = []
    for device in lab_config["devices"]:
        d_name = DEVICE_FORMAT % (device, options.lab)
        LOG.info("- %s", d_name)
        # TODO: what if the query failed?
        with suppress404():
            master.scheduler.devices.update(
                d_name, None, None, None, None, "MAINTENANCE", None
            )
            devices.append(device)

    LOG.info("[master] waiting for jobs to end:")
    lab_devices = [DEVICE_FORMAT % (d, options.lab) for d in devices]
    for device in wait_for_devices(master, zip(lab_devices, devices), True):
        LOG.info("--> [lab] release '%s'", device)
        # Only set health if current health is maintenance
        # TODO: keep track of the previous state, in case the admin set in
        # maintenance on purpose.
        with suppress404():
            if lab.scheduler.devices.show(device)["health"] != "Maintenance":
                LOG.warning("---> not in maintenance, skip")
                continue
            lab.scheduler.devices.update(
                device, None, None, None, None, "UNKNOWN", None
            )

    # Cancel the slave
    cancel_slaves(options, master_config, lab)

    return 0
