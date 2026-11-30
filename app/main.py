from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import BookingError
from app.database import get_db
from app.routers import auth, availability, bookings, businesses, services, staff

app = FastAPI(
    title="Appointment Scheduler API",
    description="A multi-tenant appointment booking API for small service businesses.",
    version="0.1.0",
)

for module in (auth, businesses, staff, services, availability, bookings):
    app.include_router(module.router)


@app.exception_handler(BookingError)
def handle_booking_error(request, error: BookingError):
    return JSONResponse({"detail": str(error)}, status_code=error.status_code)


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "connected"}
