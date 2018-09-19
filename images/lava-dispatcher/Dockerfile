FROM debian:stretch-backports

LABEL maintainer="Rémi Duraffort <remi.duraffort@linaro.org>"

ENV DEBIAN_FRONTEND noninteractive

# Install some dependencies
RUN apt-get update && \
    apt-get install --no-install-recommends -y apt-transport-https ca-certificates dfu-util gnupg git patch tftp

# Install lava-dispatcher from production repository (http one)
COPY production-repo.list /etc/apt/sources.list.d/
COPY production-repo.key.asc /tmp
RUN apt-key add /tmp/production-repo.key.asc && rm /tmp/production-repo.key.asc
RUN apt-get update && \
    apt-get install --no-install-recommends -y nfs-kernel-server tftpd-hpa unzip u-boot-tools && \
    apt-get install --no-install-recommends -y -t stretch-backports lava-dispatcher

# Install lava from git
ARG LAVA_GIT=https://git.linaro.org/lava/lava.git
RUN chmod 755 /root && \
    git clone $LAVA_GIT /root/lava && \
    rm -rf /usr/lib/python3/dist-packages/lava_common && \
    rm -rf /usr/lib/python3/dist-packages/lava_dispatcher && \
    rm -rf /usr/sbin/lava-run && \
    rm -rf /usr/bin/lava-slave && \
    ln -s /root/lava/lava_common /usr/lib/python3/dist-packages/lava_common && \
    ln -s /root/lava/lava_dispatcher /usr/lib/python3/dist-packages/lava_dispatcher && \
    ln -s /root/lava/lava/dispatcher/lava-run /usr/sbin/lava-run && \
    ln -s /root/lava/lava/dispatcher/lava-slave /usr/bin/lava-slave

# Move to the right version
# This is a seperate instruction to benefit from caching
ARG LAVA_COMMIT=origin/master
RUN cd /root/lava && \
    git fetch --all && \
    git reset --hard $LAVA_COMMIT

# entry point
COPY entrypoint.sh /root/
ENTRYPOINT ["/root/entrypoint.sh"]
