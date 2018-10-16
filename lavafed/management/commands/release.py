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

from .constants import DEVICE_FORMAT, LOG
from .db import DB, Device, DeviceType, Job, Lab, Version
from .utils import build_proxy, suppress404, wait_for_devices, build_docker_version


def cancel_slave(options, master_config, lab_proxy, s):
    LOG.info("[lab] canceling slave")
    lab = Lab.get_or_create(s, name=options.lab)
    device = Device.get(s, name="lava-slave", lab=lab)
    slave = Job.get(s, device=device, type=Job.Type.SLAVE, health=Job.Health.Unknown)
    # slave = DataDir(options.data).lab(options.lab).slave()

    if slave is None:
        LOG.info("--> already canceled")
        return

    LOG.info("-> %s", slave.lava_id)
    with suppress404():
        lab_proxy.scheduler.jobs.cancel(slave.lava_id)


def handle(options, master_config, lab_config):
    LOG.info("Release '%s'", options.lab)
    master = build_proxy(master_config)
    lab_proxy = build_proxy(lab_config)
    master_version = master.system.version()
    LOG.debug("[master] version: %s", master_version)
    LOG.debug("[lab] version: %s", lab_proxy.system.version())
    docker_version = build_docker_version(master_version)

    # check that a slave is not already running for this version
    s = DB(options)
    version = Version.get_or_create(s, version=docker_version)
    lab = Lab.get_or_create(s, name=options.lab)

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

    # List device health before acquire
    devices_health = {
        d.name: d.health
        for d in s.query(Device).filter_by(lab=lab, acquired=True).all()
    }

    for device in wait_for_devices(master, zip(lab_devices, devices), True):
        LOG.info("--> [lab] release '%s'", device)
        with suppress404():
            # Skip if the device was already released
            if device not in devices_health:
                LOG.info("----> already done, skip")
                continue
            # TODO: cancel devices jobs
            # Set health to the health when acquiring
            lab_proxy.scheduler.devices.update(
                device,
                None,
                None,
                None,
                None,
                devices_health[device].name.upper(),
                None,
            )
            # Remove device from the api
            LOG.debug(device)
            Device.get(s, name=device, lab=lab).acquired = False
            s.commit()

    # Cancel the slave
    cancel_slave(options, master_config, lab_proxy, s)

    return 0
