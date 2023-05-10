#!/bin/sh

set -e

if [ "$1" = "setup" ]
then
  apt-get update -q
  apt-get install --no-install-recommends --yes python3-requests
else
  set -x
  python3 check.py
fi
