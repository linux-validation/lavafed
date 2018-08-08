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

from .constants import API_DEVICE, API_DEVICES, API_SLAVE, DEVICE_FORMAT, LOG
from .utils import build_proxy, suppress404, wait_for_devices


def cancel_slave(options, master_config, lab):
    LOG.info("[lab] canceling slave")
    data = requests.get(
        master_config["api"]["url"] + API_SLAVE % options.lab,
        headers={"Authorization": master_config["api"]["token"]},
    ).json()

    if not data:
        LOG.info("--> already canceled")
        return

    LOG.info("-> %s", data["id"])
    with suppress404():
        lab.scheduler.jobs.cancel(data["id"])

    # Delete the slave
    requests.delete(
        master_config["api"]["url"] + API_SLAVE % options.lab,
        headers={"Authorization": master_config["api"]["token"]},
    )


def handle(options, master_config, lab_config):
    LOG.info("Release '%s'", options.lab)
    master = build_proxy(master_config)
    lab = build_proxy(lab_config)
    LOG.debug("[master] version: %s", master.system.version())
    LOG.debug("[lab] version: %s", lab.system.version())

    LOG.info("[master] release devices:")
    for device in lab_config["devices"]:
        d_name = DEVICE_FORMAT % (device, options.lab)
        LOG.info("- %s", d_name)
        with suppress404():
            if master.scheduler.devices.show(d_name)["health"] == "Maintenance":
                LOG.info("--> already done")
                continue
            master.scheduler.devices.update(
                d_name, None, None, None, None, "MAINTENANCE", None
            )

    LOG.info("[master] waiting for jobs to end:")
    devices = lab_config["devices"]
    lab_devices = [DEVICE_FORMAT % (d, options.lab) for d in devices]
    ret = requests.get(
        master_config["api"]["url"] + API_DEVICES % options.lab,
        headers={"Authorization": master_config["api"]["token"]},
    ).json()
    devices_health = {d["name"]: d["health"] for d in ret}

    for device in wait_for_devices(master, zip(lab_devices, devices), True):
        LOG.info("--> [lab] release '%s'", device)
        with suppress404():
            # Skip if the device was already released
            if device not in devices_health:
                LOG.info("----> already done, skip")
                continue
            # Set health to the health when acquiring
            lab.scheduler.devices.update(
                device, None, None, None, None, devices_health[device].upper(), None
            )
            # Remove device from the api
            requests.delete(
                master_config["api"]["url"] + API_DEVICE % (options.lab, device),
                headers={"Authorization": master_config["api"]["token"]},
            )

    # Cancel the slave
    cancel_slave(options, master_config, lab)

    return 0
