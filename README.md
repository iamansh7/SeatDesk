# SeatDesk — Part A: Seat-Inventory Database

## SQL Reports (R1–R5)

### R1 — Booking Summary for Every Route

```text
('Bengaluru', 'Chennai', 6, 24, 16440)
('Chennai', 'Bengaluru', 9, 21, 12230)
('Bengaluru', 'Hyderabad', 11, 27, 33070)
('Hyderabad', 'Bengaluru', 7, 21, 27900)
('Pune', 'Mumbai', 8, 21, 6620)
('Mumbai', 'Pune', 10, 29, 9730)
('Mumbai', 'Goa', 7, 17, 15450)
('Goa', 'Mumbai', 16, 38, 37440)
('Pune', 'Goa', 8, 24, 22100)
('Hyderabad', 'Pune', 10, 18, 14220)
```

### R2 — Bus Types with Revenue Greater Than 60000

```text
('AC Seater', 67750)
('AC Sleeper', 70000)
```

### R3 — Trips Without Any Booking

```text
(13, 'Bengaluru', 'Hyderabad', 0)
(17, 'Hyderabad', 'Bengaluru', 0)
(20, 'Hyderabad', 'Bengaluru', 0)
(50, 'Hyderabad', 'Pune', 0)
```

### R3 Interpretation

An INNER JOIN between trips and bookings would return 46 trips because only 46 of the 50 trips have at least one booking. COUNT(*) would report 1 for each of the four trips without bookings because a LEFT JOIN still produces one row with NULL values for the booking columns, and COUNT(*) counts that row.

### R4 — Held Bookings Created Before 2026-12-01 08:45:00

```text
(8, '2026-12-01 08:40:00')
(11, '2026-12-01 08:02:00')
(14, '2026-12-01 08:34:00')
(25, '2026-12-01 08:02:00')
(28, '2026-12-01 08:07:00')
(58, '2026-12-01 08:41:00')
(63, '2026-12-01 08:44:00')
(78, '2026-12-01 08:29:00')
(104, '2026-12-01 08:36:00')
(105, '2026-12-01 08:09:00')
(106, '2026-12-01 08:20:00')
(107, '2026-12-01 08:21:00')
```

### R5 — Ledger Summary by Entry Type

```text
('charge', 90, 195670)
('refund', 12, 12965)
```

**Net Ledger Amount:** 182705 INR (195670 - 12965).



---

# SeatDesk — Part B: Secured Booking API

## Project Overview

SeatDesk is a bus booking backend application built using Python, FastAPI, SQLAlchemy, and SQLite.

Part B adds secure authentication, JWT-based authorization, trip APIs, booking management, payment handling, cancellation, and operator management.

## Technology Stack

- Python
- FastAPI
- Uvicorn
- SQLAlchemy
- SQLite
- Pydantic
- bcrypt
- PyJWT

## Project Structure

```text
SeatDesk/
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── db.py
├── models.py
├── schemas.py
├── security.py
├── main.py
├── load_seed.py
├── seed_data.py
├── seed.json
├── advisories.py
├── mock_llm.py
├── sql/
└── README.md
```

## Environment Setup

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as a reference.

The environment variables are:

- DATABASE_URL
- JWT_SECRET
- JWT_EXPIRE_MINUTES

## Database Setup

Load the seed data:

```bash
python load_seed.py
```

Expected output:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

## Run the Application

```bash
python -m uvicorn main:app --port 8000
```

API base URL:

```text
http://127.0.0.1:8000
```

Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

## Part B API Endpoints

### Authentication

| Method | Endpoint |
|---|---|
| POST | /auth/register |
| POST | /auth/login |
| GET | /auth/me |

### Trips

| Method | Endpoint |
|---|---|
| GET | /trips |
| GET | /trips/{trip_id} |

### Bookings

| Method | Endpoint |
|---|---|
| POST | /bookings |
| GET | /bookings |
| POST | /bookings/{booking_id}/pay |
| PATCH | /bookings/{booking_id}/status |
| POST | /bookings/{booking_id}/cancel |

### Operator

| Method | Endpoint |
|---|---|
| GET | /operator/summary |
| POST | /operator/release-stale-holds |

### Health

| Method | Endpoint |
|---|---|
| GET | /health |

## Security

- Passwords are stored as bcrypt hashes.
- JWT tokens use the HS256 algorithm.
- Protected endpoints require Bearer authentication.
- Role-based access controls passenger, operator, and conductor permissions.
- Password hashes are excluded from API responses.

## Additional API Features

- Request processing time is returned in the `X-Process-Time` header.
- Request information is logged.
- CORS allows the configured frontend origin: `http://localhost:5500`.
- Booking notifications are written to `notifications.log`.
