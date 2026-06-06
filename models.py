from sqlalchemy import Column, ForeignKey, Integer, String, Date, Time
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    gender = Column(String, nullable=False)
    role = Column(String, nullable=False)

    appointments = relationship("Appointment", back_populates="owner", cascade="delete")



class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False) #20240125 - 2024-01-25
    #date type: im Fall von MRT, ich werde davon ausgehen, dass nur ein MRT Gruppe pro tag gemacht, und nicht mehr als eine
    time = Column(Time, nullable=False) #1030 - 10h30
    type = Column(String, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    owner = relationship("User", back_populates="appointments")