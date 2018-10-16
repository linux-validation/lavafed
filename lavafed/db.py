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


import enum

from sqlalchemy import Boolean, Column, create_engine, Enum, ForeignKey, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker

Base = declarative_base()


def _get_or_create(session, model, **kwargs):
    # filter out None values
    args = {k: v for (k, v) in kwargs.items() if v is not None}
    # Make the query
    instance = session.query(model).filter_by(**args).first()
    if instance:
        return instance
    else:
        instance = model(**kwargs)
        session.add(instance)
        session.commit()
        return instance


class Version(Base):
    __tablename__ = "versions"

    version = Column(String, primary_key=True)

    def __repr__(self):
        return "<Versions(version='%s')>" % (self.version)

    @classmethod
    def get_or_create(cls, session, version):
        return _get_or_create(session, cls, version=version)


class Lab(Base):
    __tablename__ = "labs"

    name = Column(String, primary_key=True)

    def __repr__(self):
        return "<Labs(name='%s')>" % (self.name)

    @classmethod
    def get_or_create(cls, session, name):
        return _get_or_create(session, cls, name=name)


class DeviceType(Base):
    __tablename__ = "device_types"

    name = Column(String, primary_key=True)

    def __repr__(self):
        return "<DeviceTypes(name='%s')>" % (self.name)

    @classmethod
    def get_or_create(cls, session, name):
        return _get_or_create(session, DeviceType, name=name)


class Device(Base):
    __tablename__ = "devices"

    class Health(enum.Enum):
        Good = "Good"
        Unknown = "Unknown"
        Looping = "Looping"
        Bad = "Bad"
        Maintenance = "Maintenance"
        Retired = "Retired"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    dt_name = Column(String, ForeignKey("device_types.name"))
    lab_name = Column(String, ForeignKey("labs.name"))  # TODO: should not be empty
    acquired = Column(Boolean, default=False)
    health = Column(Enum(Health), default=Health.Good)

    dt = relationship("DeviceType", backref="devices")
    lab = relationship("Lab", backref="devices")

    def __repr__(self):
        return "<Devices(id='%d', name='%s', dt='%s', lab='%s')>" % (
            self.id,
            self.name,
            self.dt_name,
            self.lab_name,
        )

    @classmethod
    def get_or_create(cls, session, name, lab, dt=None):
        return _get_or_create(session, cls, name=name, lab=lab, dt=dt)

    @classmethod
    def get(cls, session, name, lab):
        return session.query(cls).filter_by(name=name, lab=lab).first()


class Job(Base):
    class Health(enum.Enum):
        Unknown = "Unknown"
        Complete = "Complete"
        Incomplete = "Incomplete"
        Canceled = "Canceled"

    class Type(enum.Enum):
        FED = 0
        SLAVE = 1
        META = 2

    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    lava_id = Column(Integer)
    device_id = Column(Integer, ForeignKey("devices.id"))
    version_str = Column(String, ForeignKey("versions.version"))
    type = Column(Enum(Type), default=Type.FED)
    health = Column(Enum(Health), default=Health.Unknown)

    device = relationship("Device", backref="jobs")
    version = relationship("Version", backref="jobs")

    def __repr__(self):
        return "<Jobs(id='%d', device='%d', version='%s')>" % (
            self.id,
            self.device_id,
            self.version_str,
        )

    @classmethod
    def get_or_create(cls, session, device, type, lava_id):
        return _get_or_create(session, cls, device=device, type=type, lava_id=lava_id)

    @classmethod
    def get(cls, session, device, type, health):
        return session.query(cls).filter_by(device=device, type=type, health=health).first()


def DB(options):
    engine = create_engine("sqlite:///%s" % options.db, echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    Session.configure(bind=engine)
    return Session()
