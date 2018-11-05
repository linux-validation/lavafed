#!/bin/sh
export APACHE_CONFDIR=/etc/apache2
export APACHE_ENVVARS=/etc/apache2/envvars
exec apache2ctl -DFOREGROUND
