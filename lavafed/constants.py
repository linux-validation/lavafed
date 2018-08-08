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


LOG = logging.getLogger("lavafed")
LOG_FORMAT = "%(asctime)-15s %(levelname)7s %(message)s"

DEVICE_FORMAT = "%s@%s"

# TODO: should be upgraded to match more debian versions
DEBIAN_VERSION_RE = "(\d{4}\.\d+-\d+-g\w{9})-\d+\+(stretch|buster)"
VERSION_RE = "((?P<tag>\d{4}\.\d+)-(?P<commits>\d+)-g(?P<hash>\w{9}))"

# API urls
API_BASE = "/api/v0.1"
API_DEVICE = API_BASE + "/labs/%s/devices/%s/"
API_DEVICES = API_BASE + "/labs/%s/devices/"
API_JOBS_POST = API_BASE + "/jobs/"
API_SLAVE = API_BASE + "/labs/%s/slave/"

# API bottle urls
# Should be in sync with the api urls
URL_BASE = API_BASE
URL_DEVICE = URL_BASE + "/labs/<name>/devices/<device>/"
URL_DEVICES = URL_BASE + "/labs/<name>/devices/"
URL_JOBS_POST = URL_BASE + "/jobs/"
URL_SLAVE = URL_BASE + "/labs/<name>/slave/"
