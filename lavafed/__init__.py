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

import argparse
import contextlib
import logging
import pathlib
import requests
import sys
import time
from urllib.parse import urlparse
import xmlrpc.client
import yaml


###########
# Constants
###########
LOG = logging.getLogger("lavafed")
LOG_FORMAT = "%(asctime)-15s %(levelname)7s %(message)s"
DEVICE_FORMAT = "%s__%s"


###########
# Decorator
###########
@contextlib.contextmanager
def suppress404():
    try:
        yield
    except xmlrpc.client.Fault as exc:
        if exc.faultCode != 404:
            raise
        LOG.warning("--> not found")


#########
# Helpers
#########
class RequestsTransport(xmlrpc.client.Transport):
    def __init__(self, scheme):
        super().__init__()
        self.scheme = scheme

    def request(self, host, handler, data, verbose=False):
        headers = {
            "User-Agent": "lavafed",
            "Content-Type": "text/xml",
            "Accept-Encoding": "gzip",
        }
        url = "%s://%s%s" % (self.scheme, host, handler)
        try:
            response = None
            response = requests.post(url, data=data, headers=headers, timeout=20)
            response.raise_for_status()
            return self.parse_response(response)
        except xmlrpc.client.Fault:
            raise
        except Exception as e:
            if response is None:
                raise xmlrpc.client.ProtocolError(url, 500, str(e), "")
            else:
                raise xmlrpc.client.ProtocolError(
                    url, response.status_code, str(e), response.headers
                )

    def parse_response(self, resp):
        """
        Parse the xmlrpc response.
        """
        p, u = self.getparser()
        p.feed(resp.text)
        p.close()
        return u.close()


def build_proxy(config):
    (scheme, uri) = build_uri(config["url"], config["username"], config["token"])
    return xmlrpc.client.ServerProxy(
        uri, allow_none=True, transport=RequestsTransport(scheme)
    )


def build_uri(url, username, token):
    p = urlparse(url)
    uri = "%s://%s:%s@%s%s" % (p.scheme, username, token, p.netloc, p.path)
    return (p.scheme, uri)


def copy_device(device, master, lab, lab_name):
    # TODO: lab_name worker should exists before calling this!
    device_config = lab.scheduler.devices.show(device)
    device_dict = str(lab.scheduler.devices.get_dictionary(device, False))
    d_name = DEVICE_FORMAT % (device, lab_name)

    # Check that the device-type exist
    dt = device_config["device_type"]
    if dt not in [d["name"] for d in master.scheduler.device_types.list()]:
        LOG.debug("--> create device-type '%s'", dt)
        master.scheduler.device_types.add(dt, "", True, False, 24, "hours")

    # Check that the device exists
    devices = master.scheduler.devices.list()
    if d_name not in [d["hostname"] for d in devices]:
        LOG.debug("--> add device as '%s'", d_name)
        # Add in maintenance mode to have some time to add the device dictionnary
        master.scheduler.devices.add(
            d_name, dt, lab_name, None, None, True, "MAINTENANCE", None
        )
    LOG.debug("--> update device dict")
    # TODO: add the right tag
    master.scheduler.devices.set_dictionary(d_name, device_dict)
    master.scheduler.devices.update(d_name, None, None, None, None, "UNKNOWN", None)


def load_configuration(base_dir):
    config = None
    with open(base_dir / "config.yaml", "r") as f_in:
        data = f_in.read()

    try:
        config = yaml.safe_load(data)
    except yaml.YAMLError as exc:
        LOG.error("invalid configuration")
        LOG.exception(exc)

    # TODO: validate the configuration
    return config


def setup_logging(options):
    """
    Setup the log handler and the log level
    """
    if options.log_file == "-":
        handler = logging.StreamHandler(sys.stdout)
    else:
        handler = logging.handlers.WatchedFileHandler(options.log_file)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    LOG.addHandler(handler)
    if options.log_level == "DEBUG":
        LOG.setLevel(logging.DEBUG)
    elif options.log_level == "INFO":
        LOG.setLevel(logging.INFO)
    elif options.log_level == "WARNING":
        LOG.setLevel(logging.WARNING)
    else:
        LOG.setLevel(logging.ERROR)


def setup_parser():
    parser = argparse.ArgumentParser()
    loggrp = parser.add_argument_group("logging")
    loggrp.add_argument(
        "--log-level",
        choices=["DEBUG", "ERROR", "INFO", "WARN"],
        default="DEBUG",
        help="Log level, default to DEBUG",
        type=str,
    )
    loggrp.add_argument(
        "--log-file", default="-", help="Log file, default to stdout", type=str
    )

    parser.add_argument(
        "--config", default="/etc/lavafed", help="configuration directory", type=str
    )
    parser.add_argument(
        "--master", default="lava-master", help="master configuration", type=str
    )
    parser.add_argument("action", choices=["acquire", "release"])
    parser.add_argument("lab", help="lab name", type=str)

    return parser


def wait_for_devices(proxy, devices, force):
    wait_for = devices.copy()
    while wait_for:
        next_list = []
        for device in wait_for:
            ret = proxy.scheduler.devices.show(device)
            if ret["current_job"] is not None:
                LOG.debug("- %s (still in used)", device)
                next_list.append(device)
                if force:
                    proxy.scheduler.jobs.cancel(ret["current_job"])
            else:
                LOG.info("- %s", device)
        if not next_list:
            return
        time.sleep(20)
        wait_for = next_list



##########
# Handlers
##########
def handle_acquire(options, master_config, lab_config):
    # TODO: add a timeout
    # TODO: what about Ctrl+C
    LOG.info("Acquire '%s' for '%s'", options.lab, options.master)
    master = build_proxy(master_config)
    lab = build_proxy(lab_config)
    LOG.debug("master version: %s", master.system.version())
    LOG.debug("lab version: %s", lab.system.version())

    # Start the test job slave on the remote lab
    LOG.info("create slave job")
    job_tmpl = pathlib.Path(options.config) / "job.yaml.tmpl"
    with open(job_tmpl, "r") as f_in:
        data = f_in.read()
    context = {
        "name": "lavafed",
        "job_timeout": "2000", # TODO: configurable
        "timeout": "1800",  # TODO: should be computed
        "docker_image": "lavafed/lava-dispatcher",
        "worker": options.lab,
        "master_url": master_config["master"],
        "logs_url": master_config["logs"],
        "lab": options.lab,
    }
    job_def = data.format(**context)
    job_id = lab.scheduler.jobs.submit(job_def)
    LOG.debug("-> id: %s", job_id)

    # Wait for the slave to be online!
    while True:
        with contextlib.suppress(xmlrpc.client.Fault):
            ret = master.scheduler.workers.show(options.lab)
            # TODO: check that ret["last_ping"] is < 20s
            if ret["state"] == "Online":
                break
        with contextlib.suppress(xmlrpc.client.Fault):
            # Check that the job is running
            ret = lab.scheduler.jobs.show(job_id)
            if ret["state"] == "Finished":
                LOG.error("--> slave was not able to connect")
                return 1
        time.sleep(15)

    LOG.info("acquire devices:")
    devices = []
    for device in lab_config["devices"]:
        LOG.info("- %s", device)
        # TODO: check health before acquiring
        # TODO: send a mail to admins?
        with suppress404():
            lab.scheduler.devices.update(
                device, None, None, None, None, "MAINTENANCE", None
            )
            devices.append(device)

    LOG.info("waiting for jobs to finish on:")
    wait_for_devices(lab, devices, False)

    LOG.info("add to master:")
    for device in devices:
        LOG.info("- %s", device)
        copy_device(device, master, lab, options.lab)

    return 0


def handle_release(options, master_config, lab_config):
    LOG.info("Release '%s' for '%s'", options.lab, options.master)
    master = build_proxy(master_config)
    lab = build_proxy(lab_config)
    LOG.debug("master version: %s", master.system.version())
    LOG.debug("lab version: %s", lab.system.version())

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

    LOG.info("waiting for jobs to finish on:")
    wait_for_devices(master, [DEVICE_FORMAT % (d, options.lab) for d in devices], True)

    # TODO: cancel the job so the devices can't be used anymore from the master

    LOG.info("[lab] release devices:")
    for device in lab_config["devices"]:
        # Only set health if current health is maintenance
        LOG.info("- %s", device)
        with suppress404():
            if lab.scheduler.devices.show(device)["health"] != "Maintenance":
                LOG.warning("--> health changed")
                continue
            lab.scheduler.devices.update(device, None, None, None, None, "UNKNOWN", None)
    return 0


#############
# Entry point
#############
def main():
    # Setup the parser and parse the command line
    options = setup_parser().parse_args()

    # Setup the logger
    setup_logging(options)
    LOG.info("lavadfed has started")

    config_dir = pathlib.Path(options.config)
    # Check lab configuration
    LOG.debug("checking lab '%s' configuration", options.lab)
    lab_dir = config_dir / options.lab
    if not lab_dir.exists():
        LOG.error("unknown lab '%s' in '%s'", options.lab, options.config)
        return 1
    lab_config = load_configuration(lab_dir)
    if lab_config is None:
        return 1

    # Check master configuration
    LOG.debug("checking master '%s' configuration", options.master)
    master_dir = config_dir / options.master
    if not master_dir.exists():
        LOG.error("can't find master '%s' in '%s'", options.master, options.config)
        return 1
    master_config = load_configuration(master_dir)
    if master_config is None:
        return 1

    if options.action == "acquire":
        return handle_acquire(options, master_config, lab_config)
    elif options.action == "release":
        return handle_release(options, master_config, lab_config)

    return 1
