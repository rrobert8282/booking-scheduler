from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers import businesses, staff, services, availability, bookings, auth

app = FastAPI(title="Appointment Scheduler API")

app.include_router(auth.router)
app.include_router(businesses.router)
app.include_router(staff.router)
app.include_router(services.router)
app.include_router(availability.router)
app.include_router(bookings.router)


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "connected"}
