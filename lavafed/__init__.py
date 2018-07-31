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
import logging
import pathlib
import sys
import yaml

from . import acquire
from . import export
from . import release
from .constants import LOG, LOG_FORMAT


#########
# Helpers
#########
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
    # logging
    loggrp = parser.add_argument_group("logging")
    loggrp.add_argument(
        "--log-level",
        choices=["DEBUG", "ERROR", "INFO", "WARN"],
        default="DEBUG",
        help="Log level, default to DEBUG",
        type=str,
    )
    loggrp.add_argument(
        "--log-file",
        default="-",
        help="Log file, default to stdout",
        metavar="LOGFILE",
        type=str,
    )
    # configuration files
    config = parser.add_argument_group("config")
    config.add_argument(
        "--config",
        default="/etc/lavafed",
        help="configuration directory",
        metavar="DIR",
        type=pathlib.Path,
    )
    config.add_argument(
        "--templates",
        default="/usr/share/lavafed/templates",
        help="templates directory",
        metavar="DIR",
        type=pathlib.Path,
    )

    sub = parser.add_subparsers(dest="action", help="action")
    sub.required = True
    sub_acquire = sub.add_parser("acquire", help="acquire a lab")
    sub_acquire.add_argument(
        "--master", default="lava-master", help="master configuration", type=str
    )
    sub_acquire.add_argument("lab", help="lab name", type=str)

    sub_export = sub.add_parser("export", help="export the results")
    sub_export.add_argument(
        "--master", default="lava-master", help="master configuration", type=str
    )
    sub_export.add_argument("--data", default="data", help="data directory", type=str)
    sub_export.add_argument(
        "--output", default="html", help="output directory", type=str
    )

    sub_release = sub.add_parser("release", help="release a lab")
    sub_release.add_argument(
        "--master", default="lava-master", help="master configuration", type=str
    )
    sub_release.add_argument("lab", help="lab name", type=str)

    return parser


#############
# Entry point
#############
def main():
    # Setup the parser and parse the command line
    options = setup_parser().parse_args()

    # Setup the logger
    setup_logging(options)
    LOG.info("lavadfed has started")

    # Check lab configuration
    lab_config = {}
    if options.action in ["acquire", "release"]:
        LOG.debug("checking lab '%s' configuration", options.lab)
        lab_dir = options.config / options.lab
        if not lab_dir.exists():
            LOG.error("unknown lab '%s' in '%s'", options.lab, options.config)
            return 1
        lab_config = load_configuration(lab_dir)
        if lab_config is None:
            return 1

    # Check master configuration
    LOG.debug("checking master '%s' configuration", options.master)
    master_dir = options.config / options.master
    if not master_dir.exists():
        LOG.error("can't find master '%s' in '%s'", options.master, options.config)
        return 1
    master_config = load_configuration(master_dir)
    if master_config is None:
        return 1

    if options.action == "acquire":
        return acquire.handle(options, master_config, lab_config)
    elif options.action == "export":
        return export.handle(options, master_config)
    elif options.action == "release":
        return release.handle(options, master_config, lab_config)

    return 1
