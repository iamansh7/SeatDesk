
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ---------- Authentication ----------

class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)
    full_name: str


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str

    model_config = ConfigDict(from_attributes=True)


# ---------- Trips ----------

class TripResponse(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int


class TripPageResponse(BaseModel):
    items: list[TripResponse]
    total: int
    page: int
    limit: int

# ---------- AI Trip Search ----------

class TripQuery(BaseModel):
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None

class AITripSearchRequest(BaseModel):
    query: str    

# ---------- Bookings ----------

class BookingCreate(BaseModel):
    trip_id: int
    seats: int = Field(ge=1, le=6)


class BookingResponse(BaseModel):
    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str

    model_config = ConfigDict(from_attributes=True)


class BookingPageResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    page: int
    limit: int


class BookingStatusUpdate(BaseModel):
    status: Literal["boarded", "completed"]


class CancelResponse(BaseModel):
    id: int
    status: str
    refund_inr: int


# ---------- Operator ----------

class OperatorSummaryResponse(BaseModel):
    revenue_inr: int
    bookings_by_status: dict[str, int]
    busiest_route: str | None
    busiest_route_seats: int


class ReleaseStaleHoldsResponse(BaseModel):
    released: int
    booking_ids: list[int]


# ---------- Health ----------

class HealthResponse(BaseModel):
    status: str

