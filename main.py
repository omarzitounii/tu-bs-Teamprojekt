from typing import Union, Dict, List, Optional
from pydantic import BaseModel
from fastapi import FastAPI, Depends, HTTPException
from datetime import timedelta, datetime
from uuid import UUID
import models
from database import engine, SessionLocal
from sqlalchemy.orm import Session
from enum import Enum

app = FastAPI()

class Role(Enum):
    Patient = "Patient"
    Admin = "Admin"

class Gender(Enum):
    Male = "Male"
    Female = "Female"
    Other = "Other"

class Priorität(Enum):
    Notfall = "Notfall"
    Kurzfristig = "Kurzfristig"
    Langfristig = "Langfristig"

class AppointmentType(str, Enum):
    Röntgen = "Röntgen"
    CT = "CT"
    MRT_Kopf = "MRT_Kopf"
    MRT_ObereExt = "MRT_ObereExt"
    MRT_UntereExt = "MRT_UntereExt"
    MRT_ObereRumpf = "MRT_ObereRumpf"
    MRT_UntereRumpf = "MRT_UntereRumpf"

MRT_TYPES = {"MRT_Kopf", "MRT_ObereExt", "MRT_UntereExt", "MRT_ObereRumpf", "MRT_UntereRumpf"}

#create the database and tables if they doesnt exists
models.Base.metadata.create_all(bind=engine)

def get_db():
    try:
        db = SessionLocal()
        yield db
    finally:
        db.close()


class User(BaseModel):
    first_name: str 
    last_name: str 
    gender: Gender
    role: Role

class Appointment(BaseModel):
    date: str #20080915
    time: str #1423
    type: AppointmentType
    owner_id: Optional[int] = None

    
    

#Configuration class
class AppointmentConfig:
    def __init__(self, kontraindikation, rustzeit, vorbereitung, aufklaerungsbogen, methodezeit):
        self.kontraindikation = kontraindikation
        self.rustzeit = rustzeit
        self.vorbereitung = vorbereitung
        self.aufklaerungsbogen = aufklaerungsbogen
        self.methodezeit = methodezeit

# Define configurations for each appointment type
appointment_type_configs = {
    AppointmentType.CT:              AppointmentConfig(kontraindikation="-", rustzeit=0, vorbereitung="-", aufklaerungsbogen="-", methodezeit=10),  #rustzeit: 0minuten, methodezeit: 5minuten
    AppointmentType.Röntgen:         AppointmentConfig(kontraindikation="-", rustzeit=0, vorbereitung="-", aufklaerungsbogen="-", methodezeit=5), #rustzeit: 0minuten, methodezeit: 10minuten
    AppointmentType.MRT_Kopf:        AppointmentConfig(kontraindikation="-", rustzeit=20, vorbereitung="-", aufklaerungsbogen="-", methodezeit=5),  #rustzeit: 5minuten (beispiel), methodezeit beispiel
    AppointmentType.MRT_ObereExt:    AppointmentConfig(kontraindikation="-", rustzeit=20, vorbereitung="-", aufklaerungsbogen="-", methodezeit=15), #rustzeit: 5minuten (beispiel), methodezeit beispiel auch
    AppointmentType.MRT_UntereExt:   AppointmentConfig(kontraindikation="-", rustzeit=20, vorbereitung="-", aufklaerungsbogen="-", methodezeit=30), #rustzeit: 5minuten (beispiel), methodezeit beispiel auch
    AppointmentType.MRT_ObereRumpf:  AppointmentConfig(kontraindikation="-", rustzeit=20, vorbereitung="-", aufklaerungsbogen="-", methodezeit=45), #rustzeit: 5minuten (beispiel), methodezeit beispiel auch
    AppointmentType.MRT_UntereRumpf: AppointmentConfig(kontraindikation="-", rustzeit=20, vorbereitung="-", aufklaerungsbogen="-", methodezeit=60)  #rustzeit: 5minuten (beispiel), methodezeit beispiel auch
}



@app.get("/user")
def read_users(db: Session = Depends(get_db)):
    return db.query(models.User).all()


@app.post("/user")
def create_user(user: User, db: Session = Depends(get_db)):
    # Check if user already exists
    existing_user = db.query(models.User).filter(
        models.User.first_name == user.first_name,
        models.User.last_name == user.last_name,
        models.User.gender == user.gender.value,  
        models.User.role == user.role.value  
    ).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")
    
    user_model = models.User(
    first_name = user.first_name,
    last_name = user.last_name,
    gender = user.gender.value,  
    role = user.role.value
    )
    db.add(user_model)
    db.commit()
    return user


@app.get("/appointment")
def read_appointments(db: Session = Depends(get_db)):
    return db.query(models.Appointment).order_by(models.Appointment.date, models.Appointment.time).all()


@app.post("/appointment")
def create_appointment(appointment: Appointment, db: Session = Depends(get_db)):
    # Checking owner_id already exists in users Table
    if appointment.owner_id is not None:
        user = db.query(models.User).filter(models.User.id == appointment.owner_id).first()
        if not user:
            raise HTTPException(status_code = 404, detail="User not found")
        
    # Attempt to parse and validate the date
    try:
        appointment_dateformat = datetime.strptime(appointment.date, '%Y-%m-%d').date()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid date format. Please use 'YYYY-MM-DD'.")

    # Attempt to parse and validate the time
    try:
        
        appointment_timeformat = datetime.strptime(appointment.time, '%H:%M').time()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid time format. Please use 'HH:MM'.")
    
    # Check if an appointment with the same date & time already exists
    existing_appointment = db.query(models.Appointment).filter(
        models.Appointment.date == appointment_dateformat,
        models.Appointment.time == appointment_timeformat
    ).first()
    if existing_appointment:
        raise HTTPException(status_code=400, detail="Appointment with the same date and time already exists")
    
    if appointment.type in MRT_TYPES:
        # Check for existing MRT appointments on the same date, excluding the same type
        existing_mrt_appointments = db.query(models.Appointment).filter(
        models.Appointment.date == appointment_dateformat,
        models.Appointment.type.in_(MRT_TYPES),
        models.Appointment.type != appointment.type  # Exclude appointments of the same type
        ).all()
        if existing_mrt_appointments:
            raise HTTPException(status_code=400, detail="Cannot schedule an MRT appointment on this date due to an existing appointment of a different MRT type.")
    else: #For CT and Röntgen, kann man trotzdem mit MRT Gruppe gleichen Tag machen, da kein Rüstzeit
        pass

    appointment_model = models.Appointment(
    date = appointment_dateformat,
    time = appointment_timeformat,
    type = appointment.type, 
    owner_id = appointment.owner_id
    )
    db.add(appointment_model)
    db.commit()
    return appointment

# Ich werde das mit set_appointment besser wechseln, ich hatte missverstandnis (ich lösche es nicht, aber nicht nötig da Appointments sollen den Nutzer
#notfall / kurzfristig /langfristig vergeben, nicht genau)
@app.put("/updateappointment")
def update_appointment(owner_id: int, date: str, time: str, db: Session = Depends(get_db)):
    # Checking owner_id already exists in users Table
    user = db.query(models.User).filter(models.User.id == owner_id).first()
    if not user:
        raise HTTPException(status_code = 404, detail="User not found")
    # Attempt to parse and validate the date
    try:
        appointment_dateformat = datetime.strptime(date, '%Y-%m-%d').date()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid date format. Please use 'YYYY-MM-DD'.")

    # Attempt to parse and validate the time
    try:
        
        appointment_timeformat = datetime.strptime(time, '%H:%M').time()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid time format. Please use 'HH:MM'.")

    # Find the appointment with the given date, time
    appointment_model = db.query(models.Appointment).filter(
        models.Appointment.date == appointment_dateformat,
        models.Appointment.time == appointment_timeformat
    ).first()

    if appointment_model is None:
        raise HTTPException(
            status_code=404,
            detail="The Appointment does not exist"
        )
    
    if appointment_model.owner_id is not None:
        raise HTTPException(
            status_code=403,
            detail="The Appointment has already another User"
        )
    
    appointment_model.owner_id = owner_id

    db.add(appointment_model)
    db.commit()

    return appointment_model


@app.put("/setappointment")
def set_appointment(owner_id: int, type: AppointmentType, priorität: Priorität, db: Session = Depends(get_db)):
    # Checking owner_id already exists in users Table
    user = db.query(models.User).filter(models.User.id == owner_id).first()
    if not user:
        raise HTTPException(status_code = 404, detail="User not found")
    
    #read current date 
    current_date = datetime.now().date()

    # Define the search range based on priorität and find appointment with give type #Notfall: 3 days, Kurzfristig: 4days - 14 days, langfristig > 14days
    if priorität == Priorität.Notfall:
        search_start = current_date
        search_end = current_date + timedelta(days=3)

        appointment_model = db.query(models.Appointment).filter(
        models.Appointment.owner_id == None,
        models.Appointment.type == type,
        models.Appointment.date >= search_start,
        models.Appointment.date <= search_end
        ).order_by(models.Appointment.date, models.Appointment.time).first()
        
    elif priorität == Priorität.Kurzfristig:
        search_start = current_date + timedelta(days=4)
        search_end = current_date + timedelta(days=14)

        appointment_model = db.query(models.Appointment).filter(
        models.Appointment.owner_id == None,
        models.Appointment.type == type,
        models.Appointment.date >= search_start,
        models.Appointment.date <= search_end
        ).order_by(models.Appointment.date, models.Appointment.time).first()

    elif priorität == Priorität.Langfristig:
        search_start = current_date + timedelta(days=15)

        appointment_model = db.query(models.Appointment).filter(
        models.Appointment.owner_id == None,
        models.Appointment.type == type,
        models.Appointment.date >= search_start
        ).order_by(models.Appointment.date, models.Appointment.time).first()

    if appointment_model:
        appointment_model.owner_id = owner_id
        db.add(appointment_model)
        db.commit()
        return appointment_model
    else:
        return "Couldn't find an available Termin"

@app.delete("/appointment")
def cancel_and_reschedule(date: str, time: str,condition: bool, priorität: Priorität, db: Session = Depends(get_db)): #condition: 0 => cancel and look new Appointment for the patient; 1 => cancel and zurückschiebung der Appointments
    # Attempt to parse and validate the date
    try:
        appointment_dateformat = datetime.strptime(date, '%Y-%m-%d').date()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid date format. Please use 'YYYY-MM-DD'.")

    # Attempt to parse and validate the time
    try:
        appointment_timeformat = datetime.strptime(time, '%H:%M').time()
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid time format. Please use 'HH:MM'.")
    
    #Check if den Termin überhaupt exists
    appointment_model = db.query(models.Appointment).filter(
        models.Appointment.date == appointment_dateformat,
        models.Appointment.time == appointment_timeformat
    ).first()
    if appointment_model is None:
        raise HTTPException(status_code=404, detail="Appointment does not exist")
    
    type = appointment_model.type
    id = appointment_model.id

    #condition: 0 => Delete old Termin and search new Termin for the Patient
    if not condition:
        # Same code as in set_appointment, 
        # Define the search range based on priorität and find appointment with give type #Notfall: 3 days, Kurzfristig: 4days - 14 days, langfristig > 14days
        current_date = datetime.now().date()
        if priorität == Priorität.Notfall:
            search_start = current_date
            search_end = current_date + timedelta(days=3)

            next_available_appointment = db.query(models.Appointment).filter(
            models.Appointment.owner_id == None,
            models.Appointment.type == type,
            models.Appointment.date >= search_start,
            models.Appointment.date > appointment_model.date,
            models.Appointment.date <= search_end
            ).order_by(models.Appointment.date, models.Appointment.time).first()
            
        elif priorität == Priorität.Kurzfristig:
            search_start = current_date + timedelta(days=4)
            search_end = current_date + timedelta(days=14)

            next_available_appointment = db.query(models.Appointment).filter(
            models.Appointment.owner_id == None,
            models.Appointment.type == type,
            models.Appointment.date >= search_start,
            models.Appointment.date > appointment_model.date,
            models.Appointment.date <= search_end
            ).order_by(models.Appointment.date, models.Appointment.time).first()

        elif priorität == Priorität.Langfristig:
            search_start = current_date + timedelta(days=15)

            next_available_appointment = db.query(models.Appointment).filter(
            models.Appointment.owner_id == None,
            models.Appointment.type == type,
            models.Appointment.date >= search_start,
            models.Appointment.date > appointment_model.date,
            ).order_by(models.Appointment.date, models.Appointment.time).first()
    
        if next_available_appointment:
            #Cancel den Termin (set owner_id = 0 instead of deleting the whole Appointment)
            appointment_model.owner_id = None
            # Assign the next available appointment to the patient
            next_available_appointment.owner_id = id
            # update database
            db.commit()
            return {"message": "Appointment rescheduled", "new_date": str(next_available_appointment.date), "new_time": str(next_available_appointment.time)}
        else:
            return {"message": "No available Slots für reschudelung, Please tell the admins to create new Slots"}

    #condition: 1 => Termin deleted (but no verschiebung), zurückschiebung der andere Termine
    if condition:
        next_available_appointment = db.query(models.Appointment).filter(
            models.Appointment.date > appointment_dateformat,
            models.Appointment.type == type,
            models.Appointment.owner_id != None
        ).order_by(models.Appointment.date, models.Appointment.time).first()

        if next_available_appointment:
            appointment_model.owner_id = next_available_appointment.owner_id
            next_available_appointment.owner_id = None
            db.commit()
            print(f"After commit: Original Appointment Owner ID = {appointment_model.owner_id}")
            print(f"After commit: Next Available Appointment Owner ID = {next_available_appointment.owner_id}")
            # Now Rekursiv zurückschiebung der next_availabe_appointment, da sein owner_id ist jetzt Null und kann von anderem person verwendet
            cancel_and_reschedule(next_available_appointment.date.strftime('%Y-%m-%d'), next_available_appointment.time.strftime('%H:%M'), True, db)
            return "Reschudeled"
        else:
            appointment_model.owner_id = None
            db.commit()
            return "Keine zurückschiebung der Termin mehr möglich"
    