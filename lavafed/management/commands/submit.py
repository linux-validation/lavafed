# vim: set ts=4

# Copyright 2023 Linaro Ltd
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
import logging
from pathlib import Path
import time
import xmlrpc.client
import yaml

from django.core.management.base import BaseCommand

from lavafed.constants import API_URL, LOG_FORMAT
from lavafed.models import DeviceType, Job, Lab, Version
from lavafed.utils import (
    build_docker_version,
    build_proxy,
    render_template,
)


SHARE = (Path(__file__) / ".." / ".." / ".." / ".." / "share").resolve()
CONFIG = SHARE / "config.yaml"
TEMPLATES = SHARE / "templates"


class Command(BaseCommand):
    help = "acquire lab device"

    def setup_logging(self, logger_name, level, log_file, log_format):
        # Create the logger
        self.logger = logging.getLogger(logger_name)
        if log_file == "-":
            handler = logging.StreamHandler()
        else:
            handler = logging.handlers.WatchedFileHandler(log_file)
        handler.setFormatter(logging.Formatter(log_format))
        self.logger.addHandler(handler)

        # Set log level
        if level == "ERROR":
            self.logger.setLevel(logging.ERROR)
        elif level == "WARN":
            self.logger.setLevel(logging.WARN)
        elif level == "INFO":
            self.logger.setLevel(logging.INFO)
        else:
            self.logger.setLevel(logging.DEBUG)

    def add_arguments(self, parser):
        log = parser.add_argument_group("logging")
        log.add_argument(
            "-l",
            "--level",
            default="DEBUG",
            help="Logging level (ERROR, WARN, INFO, DEBUG) " "Default: DEBUG",
        )

        log.add_argument("-o", "--log-file", default="-", help="Logging file path")

        parser.add_argument("--api-url", help="lab url", default=API_URL, type=str)
        parser.add_argument("--api-token", help="lab url", type=str, required=True)

        parser.add_argument("--url", help="lab url", type=str, required=True)
        parser.add_argument("--username", help="lab username", type=str, required=True)
        parser.add_argument("--token", help="lab token", type=str, required=True)
        parser.add_argument("lab", help="lab name", type=str)

    def handle(self, *args, **kwargs):
        # Initialize logging.
        self.setup_logging("lavafed", kwargs["level"], kwargs["log_file"], LOG_FORMAT)

        # Setup xmlrpc proxies
        self.logger.info("[INIT] Start xmlrpc proxies")
        self.proxy = build_proxy(
            url=kwargs["url"],
            username=kwargs["username"],
            token=kwargs["token"],
        )
        self.server_version = self.proxy.system.version()
        self.logger.info("[INIT] * server version %s", self.server_version)

        # List jobs that where already submitted
        version, _ = Version.objects.get_or_create(version=self.server_version)
        lab, _ = Lab.objects.get_or_create(name=kwargs["lab"])
        jobs = [j.name for j in Job.objects.filter(version=version, lab=lab)]

        self.logger.info("Jobs already submitted (%d)", len(jobs))
        for job in jobs:
            self.logger.info("* %s", job)

        # Load configuration
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))

        self.logger.info("Submit jobs")
        for job in config[kwargs["lab"]]["jobs"]:
            self.logger.info("* %s", job)

            context = {
                "lab_name": kwargs["lab"],
                "arch": config[kwargs["lab"]]["arch"],
                "version": version.version,
                "api_url": kwargs["api_url"],
                "api_token": kwargs["api_token"],
                "job_url": config[kwargs["lab"]]["job_url"],
            }
            job_def = render_template(TEMPLATES / job, TEMPLATES, **context)

            if job_def is None:
                self.logger.error("--> Unable to render template '%s'", job)
                continue

            metadata = yaml.safe_load(job_def)["metadata"]
            job_name = metadata["job.name"]
            device_type = metadata["device.type"]

            # Check that the job was not already submitted
            if job_name in jobs:
                self.logger.info("--> Already submitted")
                continue
            dt, _ = DeviceType.objects.get_or_create(name=device_type)
            job_id = self.proxy.scheduler.jobs.submit(job_def)
            self.logger.debug("---> %s", job_id)
            # record the job
            Job.objects.create(
                name=job_name,
                dt=dt,
                lab=lab,
                lava=job_id,
                url=config[kwargs["lab"]]["job_url"].format(id=job_id),
                version=version,
                arch=Job.ARCH_REVERSE[config[kwargs["lab"]]["arch"]],
            )
