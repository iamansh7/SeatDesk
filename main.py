
import time
from datetime import datetime, timedelta
import advisories
from algo import merge_sorted, cosine_similarity
from mock_llm import mock_embed
from llm_client import extract_trip_query

from fastapi import (
    FastAPI, Depends, HTTPException, Query, BackgroundTasks
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

import seed_data
from db import Base, engine, get_db
from models import User, Route, Trip, Booking, Ledger
from schemas import (
    HealthResponse,
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    UserResponse,
    TripResponse,
    TripPageResponse,
    TripQuery,
    AITripSearchRequest,
    BookingCreate,
    BookingResponse,
    BookingPageResponse,
    BookingStatusUpdate,
    CancelResponse,
    OperatorSummaryResponse,
    ReleaseStaleHoldsResponse,
)

from security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_roles,
)

# ---------- Application Setup ----------

app = FastAPI(title="SeatDesk API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:5501",
        "http://127.0.0.1:5501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Use the fixed assignment time, not the computer clock
DESK_NOW = datetime.strptime(
    seed_data.DESK_NOW,
    "%Y-%m-%d %H:%M:%S"
)


# ---------- Middleware ----------

@app.middleware("http")
async def process_time_middleware(request, call_next):
    start_time = time.perf_counter()

    response = await call_next(request)

    elapsed = time.perf_counter() - start_time

    response.headers["X-Process-Time"] = f"{elapsed:.6f}"

    print(
        f"{request.method} {request.url.path} "
        f"{response.status_code} {elapsed:.6f}s"
    )

    return response


# ---------- Helper Functions ----------

def get_seats_left(db: Session, trip: Trip) -> int:
    booked_seats = (
        db.query(func.coalesce(func.sum(Booking.seats), 0))
        .filter(
            Booking.trip_id == trip.id,
            Booking.status.in_([
                "held", "confirmed", "boarded", "completed"
            ])
        )
        .scalar()
    )

    return trip.total_seats - booked_seats


def make_trip_response(db: Session, trip: Trip) -> dict:
    route = db.query(Route).filter(
        Route.id == trip.route_id
    ).first()

    return {
        "id": trip.id,
        "origin": route.origin,
        "destination": route.destination,
        "operator": trip.operator,
        "departure_at": trip.departure_at,
        "bus_type": trip.bus_type,
        "fare_inr": trip.fare_inr,
        "seats_left": get_seats_left(db, trip),
    }


# ---------- Health ----------

@app.get("/health", response_model=HealthResponse)
def health_check():
    return {"status": "ok"}


# ---------- Authentication ----------

@app.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=201
)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):
    password_bytes = data.password.encode("utf-8")

    if len(password_bytes) > 72:
        raise HTTPException(
            status_code=422,
            detail="Password cannot exceed 72 bytes"
        )

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role="passenger"
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer"
    }


@app.post("/auth/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if not user or not verify_password(
        data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Wrong email or password"
        )

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer"
    }


@app.get("/auth/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user)
):
    return current_user


# ---------- Trips ----------

@app.get("/trips", response_model=TripPageResponse)
def list_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(None, gt=0),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    query = (
        db.query(Trip)
        .join(Route, Trip.route_id == Route.id)
        .filter(Trip.departure_at >= seed_data.DESK_NOW)
    )

    if origin:
        query = query.filter(
            func.lower(Route.origin) == origin.lower()
        )

    if destination:
        query = query.filter(
            func.lower(Route.destination) == destination.lower()
        )

    if bus_type:
        query = query.filter(
            func.lower(Trip.bus_type) == bus_type.lower()
        )

    if max_fare is not None:
        query = query.filter(Trip.fare_inr <= max_fare)

    total = query.count()

    trips = (
        query.order_by(Trip.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = [
        make_trip_response(db, trip)
        for trip in trips
    ]

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit
    }


@app.get("/trips/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: int,
    db: Session = Depends(get_db)
):
    trip = db.query(Trip).filter(
        Trip.id == trip_id
    ).first()

    if not trip:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    return make_trip_response(db, trip)


# ---------- Route Timetable ----------

@app.get("/routes/{route_id}/timetable")
def get_route_timetable(
    route_id: int,
    operator_a: str,
    operator_b: str,
    db: Session = Depends(get_db)
):
    route = db.query(Route).filter(
        Route.id == route_id
    ).first()

    if not route:
        raise HTTPException(
            status_code=404,
            detail="Route not found"
        )

    trips_a = (
        db.query(Trip)
        .filter(
            Trip.route_id == route_id,
            Trip.operator == operator_a,
            Trip.departure_at >= seed_data.DESK_NOW
        )
        .order_by(Trip.departure_at.asc())
        .all()
    )

    trips_b = (
        db.query(Trip)
        .filter(
            Trip.route_id == route_id,
            Trip.operator == operator_b,
            Trip.departure_at >= seed_data.DESK_NOW
        )
        .order_by(Trip.departure_at.asc())
        .all()
    )

    merged_trips = merge_sorted(
        trips_a,
        trips_b,
        key=lambda trip: trip.departure_at
    )

    return [
        {
            "trip_id": trip.id,
            "operator": trip.operator,
            "departure_at": trip.departure_at
        }
        for trip in merged_trips
    ]



# ---------- Booking Notification ----------

def write_notification(booking_id: int):
    with open("notifications.log", "a", encoding="utf-8") as file:
        file.write(f"booking {booking_id}: new booking created\n")


# ---------- Create Booking ----------

@app.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=201
)
def create_booking(
    data: BookingCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("passenger"))
):
    trip = db.query(Trip).filter(
        Trip.id == data.trip_id
    ).first()

    if not trip:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    if trip.departure_at < seed_data.DESK_NOW:
        raise HTTPException(
            status_code=400,
            detail="Cannot book a departed trip"
        )

    seats_left = get_seats_left(db, trip)

    if data.seats > seats_left:
        raise HTTPException(
            status_code=400,
            detail=f"Only {seats_left} seats left"
        )

    booking = Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=data.seats,
        amount_inr=data.seats * trip.fare_inr,
        status="held",
        created_at=seed_data.DESK_NOW
    )

    db.add(booking)
    db.commit()
    db.refresh(booking)

    background_tasks.add_task(
        write_notification,
        booking.id
    )

    return booking


# ---------- List Bookings ----------

@app.get("/bookings", response_model=BookingPageResponse)
def list_bookings(
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == "conductor":
        raise HTTPException(
            status_code=403,
            detail="Conductors cannot view bookings"
        )

    query = db.query(Booking)

    if current_user.role == "passenger":
        query = query.filter(
            Booking.passenger_id == current_user.id
        )

    if status_filter:
        query = query.filter(
            Booking.status == status_filter
        )

    total = query.count()

    bookings = (
        query.order_by(Booking.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "items": bookings,
        "total": total,
        "page": page,
        "limit": limit
    }


# ---------- Pay for Booking ----------

@app.post(
    "/bookings/{booking_id}/pay",
    response_model=BookingResponse
)
def pay_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("passenger"))
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    if booking.passenger_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot pay for another passenger's booking"
        )

    if booking.status != "held":
        raise HTTPException(
            status_code=400,
            detail="Only held bookings can be paid"
        )

    booking.status = "confirmed"

    ledger_entry = Ledger(
        booking_id=booking.id,
        entry_type="charge",
        amount_inr=booking.amount_inr
    )

    db.add(ledger_entry)
    db.commit()
    db.refresh(booking)

    return booking


# ---------- Update Booking Status ----------

@app.patch(
    "/bookings/{booking_id}/status",
    response_model=BookingResponse
)
def update_booking_status(
    booking_id: int,
    data: BookingStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("operator", "conductor")
    )
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    valid_transitions = {
        "confirmed": "boarded",
        "boarded": "completed"
    }

    expected_status = valid_transitions.get(booking.status)

    if expected_status != data.status:
        raise HTTPException(
            status_code=400,
            detail="Invalid booking status transition"
        )

    booking.status = data.status

    db.commit()
    db.refresh(booking)

    return booking


# ---------- Cancel Booking ----------

@app.post(
    "/bookings/{booking_id}/cancel",
    response_model=CancelResponse
)
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("passenger"))
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if not booking:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    if booking.passenger_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot cancel another passenger's booking"
        )

    if booking.status not in ("held", "confirmed"):
        raise HTTPException(
            status_code=400,
            detail="This booking cannot be cancelled"
        )

    refund_amount = 0

    if booking.status == "confirmed":
        trip = db.query(Trip).filter(
            Trip.id == booking.trip_id
        ).first()

        departure = datetime.strptime(
            trip.departure_at,
            "%Y-%m-%d %H:%M:%S"
        )

        hours_until = (
            departure - DESK_NOW
        ).total_seconds() / 3600

        if hours_until >= 24:
            refund_percentage = 90
        elif hours_until >= 12:
            refund_percentage = 50
        else:
            refund_percentage = 0

        refund_amount = (
            booking.amount_inr * refund_percentage // 100
        )

        if refund_amount > 0:
            ledger_entry = Ledger(
                booking_id=booking.id,
                entry_type="refund",
                amount_inr=refund_amount
            )
            db.add(ledger_entry)

    booking.status = "cancelled"

    db.commit()

    return {
        "id": booking.id,
        "status": "cancelled",
        "refund_inr": refund_amount
    }



# ---------- Operator Summary ----------

@app.get(
    "/operator/summary",
    response_model=OperatorSummaryResponse
)
def operator_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("operator"))
):
    charges = (
        db.query(func.coalesce(func.sum(Ledger.amount_inr), 0))
        .filter(Ledger.entry_type == "charge")
        .scalar()
    )

    refunds = (
        db.query(func.coalesce(func.sum(Ledger.amount_inr), 0))
        .filter(Ledger.entry_type == "refund")
        .scalar()
    )

    revenue = charges - refunds

    status_counts = (
        db.query(Booking.status, func.count(Booking.id))
        .group_by(Booking.status)
        .all()
    )

    bookings_by_status = {
        status: count
        for status, count in status_counts
    }

    busiest = (
        db.query(
            Route.origin,
            Route.destination,
            func.sum(Booking.seats).label("total_seats"),
            Route.id
        )
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .filter(Booking.status != "cancelled")
        .group_by(Route.id, Route.origin, Route.destination)
        .order_by(
            func.sum(Booking.seats).desc(),
            Route.id.asc()
        )
        .first()
    )

    if busiest:
        busiest_route = (
            f"{busiest.origin} to {busiest.destination}"
        )
        busiest_route_seats = int(busiest.total_seats)
    else:
        busiest_route = None
        busiest_route_seats = 0

    return {
        "revenue_inr": revenue,
        "bookings_by_status": bookings_by_status,
        "busiest_route": busiest_route,
        "busiest_route_seats": busiest_route_seats
    }


# ---------- Release Stale Holds ----------

@app.post(
    "/operator/release-stale-holds",
    response_model=ReleaseStaleHoldsResponse
)
def release_stale_holds(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("operator"))
):
    held_bookings = (
        db.query(Booking)
        .filter(Booking.status == "held")
        .order_by(Booking.id.asc())
        .all()
    )

    released_ids = []

    for booking in held_bookings:
        created_at = datetime.strptime(
            booking.created_at,
            "%Y-%m-%d %H:%M:%S"
        )

        age = DESK_NOW - created_at

        if age > timedelta(minutes=15):
            booking.status = "cancelled"
            released_ids.append(booking.id)

    db.commit()

    return {
        "released": len(released_ids),
        "booking_ids": released_ids
    }
# ---------- AI Trip Search ----------

@app.post("/ai/search")
def ai_trip_search(
    payload: AITripSearchRequest,
    db: Session = Depends(get_db)
):
    try:
        parsed = extract_trip_query(payload.query)
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc)
        )

    query = (
        db.query(Trip)
        .join(Route, Trip.route_id == Route.id)
        .filter(Trip.departure_at >= seed_data.DESK_NOW)
    )

    if parsed.origin:
        query = query.filter(
            func.lower(Route.origin) == parsed.origin.lower()
        )

    if parsed.destination:
        query = query.filter(
            func.lower(Route.destination) == parsed.destination.lower()
        )

    if parsed.bus_type:
        query = query.filter(
            func.lower(Trip.bus_type) == parsed.bus_type.lower()
        )

    if parsed.max_fare_inr is not None:
        query = query.filter(
            Trip.fare_inr <= parsed.max_fare_inr
        )

    total = query.count()

    trips = (
        query.order_by(Trip.id.asc())
        .limit(5)
        .all()
    )

    items = [
        make_trip_response(db, trip)
        for trip in trips
    ]

    return {
        "parsed": parsed.model_dump(),
        "total": total,
        "trips": items
    }


# ---------- Advisory Search ----------

@app.get("/advisories/search")
def search_advisories(
    q: str = Query(..., min_length=3),
    top_k: int = Query(3, ge=1, le=8)
):
    query_vector = mock_embed(q)

    results = []

    for advisory in advisories.ADVISORIES:
        advisory_text = advisory["title"] + " " + advisory["text"]
        advisory_vector = mock_embed(advisory_text)

        score = cosine_similarity(query_vector, advisory_vector)

        results.append({
            "id": advisory["id"],
            "title": advisory["title"],
            "score": round(score, 4)
        })

    results.sort(key=lambda item: (-item["score"], item["id"]))

    return results[:top_k]