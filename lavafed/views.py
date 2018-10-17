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

from django.shortcuts import get_object_or_404, render

from .models import Device, DeviceType, Lab, Version


def home(request):
    return render(request, "lavafed/home.html", {})


def devices(request):
    devices = Device.objects.all().order_by("name", "lab__name")
    return render(request, "lavafed/devices.html", {"devices": devices})


def device_types(request):
    dts = DeviceType.objects.all().order_by("name")
    return render(request, "lavafed/device_types.html", {"dts": dts})


def labs(request):
    labs = Lab.objects.all().order_by("name")
    return render(request, "lavafed/labs.html", {"labs": labs})


def lab_show(request, lab):
    lab = get_object_or_404(Lab, name=lab)
    return render(request, "lavafed/lab_show.html", {"lab": lab})


def versions(request):
    versions = Version.objects.all().order_by("version")
    return render(request, "lavafed/versions.html", {"versions": versions})


def version_show(request, version):
    version = get_object_or_404(Version, version=version)
    jobs = version.job_set.order_by("device__name", "device__lab__name", "name")
    return render(
        request, "lavafed/version_show.html", {"jobs": jobs, "version": version}
    )
