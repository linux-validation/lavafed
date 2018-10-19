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

import json
import yaml

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Device, DeviceType, Job, Lab, Version


@csrf_exempt
@require_POST
def api_v0_1_jobs(request):
    data = json.loads(request.body.decode("utf-8"))
    job_def = data["definition"]
    job_def_data = yaml.safe_load(job_def)
    metadata = job_def_data["metadata"]

    # Find the right object
    lab = Lab.objects.get(name=metadata["lab.name"])
    dt = DeviceType.objects.get(name=metadata["device.type"])
    device = Device.objects.get(name=metadata["device.name"], dt=dt, lab=lab)
    version = Version.objects.get(version=metadata["slave.version"])
    job = Job.objects.get(device=device, version=version)

    # Save the job health
    job.health = Job.HEALTH_REVERSE[data["health_string"]]
    job.save()

    # TODO: save the job logs, results, ...

    return HttpResponse("ok")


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
