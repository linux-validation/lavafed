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

import contextlib
import datetime
import jinja2
import pytz
import re
import requests
import time
from urllib.parse import urlparse
import xmlrpc.client

from django.utils import timezone

from .constants import CFG_DURATION_RE, CFG_STARTING_RE, VERSION_TAGS_RE, VERSION_RE


###########
# Decorator
###########
@contextlib.contextmanager
def suppress404(logger):
    try:
        yield
    except xmlrpc.client.Fault as exc:
        if exc.faultCode != 404:
            raise
        if logger is not None:
            logger.warning("--> not found")


#######
# Class
#######
class RequestsTransport(xmlrpc.client.Transport):
    def __init__(self, scheme):
        super().__init__()
        self.scheme = scheme

    def request(self, host, handler, request_body, verbose=False):
        headers = {
            "User-Agent": "lavafed",
            "Content-Type": "text/xml",
            "Accept-Encoding": "gzip",
        }
        url = "%s://%s%s" % (self.scheme, host, handler)
        try:
            response = None
            response = requests.post(
                url, data=request_body, headers=headers, timeout=20
            )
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

    def parse_response(self, response):
        """
        Parse the xmlrpc response.
        """
        p, u = self.getparser()
        p.feed(response.text)
        p.close()
        return u.close()


#########
# Helpers
#########
def build_docker_version(version):
    match = re.compile(VERSION_RE).match(version)
    if match is not None:
        data = match.groupdict()
        return "%s.%s.g%s" % (data["tag"], data["commits"], data["hash"])

    match = re.compile(VERSION_TAGS_RE).match(version)
    if match is not None:
        data = match.groupdict()
        return match.groupdict()["tag"]
    raise Exception("Unable to match version '%s'" % version)


def build_proxy(config):
    (scheme, uri) = build_uri(config["url"], config["username"], config["token"])
    return xmlrpc.client.ServerProxy(
        uri, allow_none=True, transport=RequestsTransport(scheme)
    )


def build_uri(url, username, token):
    p = urlparse(url)
    uri = "%s://%s:%s@%s%s" % (p.scheme, username, token, p.netloc, p.path)
    return (p.scheme, uri)


def render_template(f_template, base_dir, **kwargs):
    env = jinja2.Environment(  # nosec - rendering yaml
        autoescape=False,
        loader=jinja2.FileSystemLoader([str(base_dir)]),
        undefined=jinja2.StrictUndefined,
    )
    data = f_template.read_text(encoding="utf-8")
    template = env.from_string(data)
    try:
        return template.render(**kwargs)
    except jinja2.TemplateNotFound:
        return None
