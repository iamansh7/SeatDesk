# SeatDesk

SeatDesk is a bus-booking project with a FastAPI backend and a static HTML, CSS, and JavaScript frontend. The backend uses SQLAlchemy, SQLite, Pydantic, bcrypt, and JWT authentication.

## Run

Install dependencies from the project root:

```bash
python -m pip install -r requirements.txt
```

To load the baseline seed data, configure `DATABASE_URL` as described below, then run:

```bash
python load_seed.py
```

**Warning:** `load_seed.py` drops and recreates the tables before loading data. Use it only with a new or disposable database if existing records must be preserved. Expected output:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

Start the API in one terminal:

```bash
python -m uvicorn main:app --port 8000
```

In VS Code, open `web/index.html` and start it with the Live Server extension. Use host `localhost` and port `5500`; the page's origin must be `http://localhost:5500`.

API documentation is available at `http://127.0.0.1:8000/docs`.

## Configuration

Create a local `.env` file using `.env.example` as a reference. Do not commit `.env` or reuse a public sample JWT secret; set a unique local `JWT_SECRET`.

| Variable | Behavior |
|---|---|
| `DATABASE_URL` | SQLAlchemy database URL. Defaults to `sqlite:///./seatdesk.db`. |
| `JWT_SECRET` | Required for JWT signing; the application raises an error if it is missing. |
| `JWT_EXPIRE_MINUTES` | JWT expiry in minutes; defaults to `60`. |
| `LLM_MODE` | Defaults to `mock`. The implemented trip-search parser supports mock mode only. |

The current CORS configuration allows exactly `http://localhost:5500`. `127.0.0.1` and other ports are different origins and are not in the current allowlist.

Passwords are hashed with bcrypt. JWTs use HS256. Role-based access controls passenger, operator, and conductor permissions. Password hashes are excluded from API responses. The mock LLM and embedding implementations are deterministic and do not call an external service.

The API adds request processing time in the `X-Process-Time` response header and logs request method, path, status, and elapsed time. New booking notifications are written to `notifications.log`.

## Endpoint table

| Method | Endpoint | Access and behavior |
|---|---|---|
| GET | `/health` | Public health response. |
| POST | `/auth/register` | Public; creates a passenger account and returns a bearer token. |
| POST | `/auth/login` | Public; returns a bearer token. |
| GET | `/auth/me` | Authenticated user profile. |
| GET | `/trips` | Public, paginated future trips; supports origin, destination, bus type, and maximum-fare filters. |
| GET | `/trips/{trip_id}` | Public trip details. |
| GET | `/routes/{route_id}/timetable?operator_a=...&operator_b=...` | Public; merges future departures for the two required operators. |
| POST | `/ai/search` | Public; accepts `{"query": "..."}`, returns parsed criteria, total matches, and up to five trips. |
| GET | `/advisories/search?q=...&top_k=...` | Public; returns ranked advisory IDs, titles, and similarity scores. |
| POST | `/bookings` | Passenger bearer token; creates a held booking. |
| GET | `/bookings` | Authenticated; passengers see their own bookings, operators can list bookings, and conductors are denied. |
| POST | `/bookings/{booking_id}/pay` | Passenger bearer token; pays their own held booking. |
| PATCH | `/bookings/{booking_id}/status` | Operator or conductor; advances a valid booking status. |
| POST | `/bookings/{booking_id}/cancel` | Passenger bearer token; cancels their own eligible booking. |
| GET | `/operator/summary` | Operator bearer token. |
| POST | `/operator/release-stale-holds` | Operator bearer token; marks holds older than 15 minutes cancelled when invoked. |

The timetable endpoint returns a list containing `trip_id`, `operator`, and `departure_at`. The AI search recognizes the six configured cities, fare phrases, and bus-type phrases in the mock parser. The advisory search accepts `q` with at least three characters and `top_k` from 1 through 8 (default 3).

The booking status endpoint permits `confirmed` → `boarded` → `completed`. Cancellation refunds for confirmed bookings are calculated using the fixed assignment time: 90% at least 24 hours before departure, 50% from 12 to under 24 hours, and 0% inside 12 hours. Stale-hold release is operator-triggered; payment currently checks that a booking is held but does not independently check its age.

The frontend provides login, trip search by origin/destination/maximum fare, dynamic trip cards, seat availability, and booking of one seat after login. It stores the access token in local storage and refreshes the trip list after a successful booking. The page uses the browser hostname to call the API on port 8000. Responsive styling and low-seat styling (five or fewer seats) are included.

## Algorithms

The following complexities are derived from the current implementations; they are code-inspection results, not benchmark measurements. Let `n` and `m` be input lengths, `u` the number of distinct passenger-trip pairs, and `k` the number of matching index pairs.

| Function | Behavior | Time complexity | Extra space |
|---|---|---:|---:|
| `merge_sorted(a, b)` | Merges sorted inputs; equal keys from `a` come first. | `O(n + m)` | `O(n + m)` |
| `second_highest_fare(fares)` | Returns the second-largest distinct fare or `None`. | `O(n)` | `O(1)` |
| `duplicate_bookings(bookings)` | Returns sorted passenger-trip pairs occurring more than once. | Average `O(n + u log u)` | `O(u)` |
| `pairs_for_budget_nested(fares, budget)` | Checks every index pair and returns matching pairs plus a comparison count. | `O(n²)` | `O(k)` for results |
| `pairs_for_budget_hashed(fares, budget)` | Uses a dictionary to find matching index pairs and returns a lookup count. | Average `O(n + k log k)`, including result sorting | `O(n + k)` |
| `cosine_similarity(a, b)` | Calculates cosine similarity; returns `0.0` if either vector has zero magnitude. | `O(n + m)` | `O(1)` |

`cosine_similarity` uses `zip` for the dot product, so vectors of unequal lengths are silently truncated for that calculation.

The mapping of these functions to assignment checkpoints C1–C4 is not established by the project files.

## Verification log

### Backend walkthrough W01–W28

The original sequential full run used a uniquely named SQLite database under the OS temporary directory, verified its `DATABASE_URL` before table creation, and did not use either project database. It reported **27 PASS, 1 FAIL, 0 NOT TESTED**: W07 returned HTTP 400 before the duplicate-registration status was corrected.

W07 was then re-run separately after the correction, using a fresh temporary database. That focused request returned HTTP 409 with the expected response. No other W checks were run in that focused rerun. The results below distinguish the original full run from the later W07 verification. Detailed request and response evidence is in [the walkthrough report](./tests/WALKTHROUGH_REPORT.md). Credentials and tokens are redacted.

| ID | Request and actual evidence | Result |
|---|---|---|
| W01 | `GET /health` → 200, `{"status":"ok"}`. | PASS |
| W02 | `POST /auth/login` with seeded user credentials → 200; bearer token returned (redacted). | PASS |
| W03 | `POST /auth/login` with invalid credentials → 401. | PASS |
| W04 | `GET /auth/me` without a token → 401. | PASS |
| W05 | `GET /auth/me` with a valid token → 200; profile `id=5`, `full_name=Aarav Rao`, `role=passenger` (email redacted). | PASS |
| W06 | `POST /auth/register` for a new user → 201; token returned (redacted). | PASS |
| W07 | **Focused post-correction rerun:** `POST /auth/register` using an existing seeded email → 409, `{"detail":"Email already registered"}`. The original full run had returned 400 before the correction. | PASS (focused rerun) |
| W08 | `GET /trips` → 200; total 40, page 1, limit 10; first IDs `[2,3,4,5,7,8,9,10,12,13]`. First item: trip 2, Bengaluru–Chennai, Highway Kings, `2026-12-01 18:00:00`, AC Sleeper, INR 920, 26 seats. `X-Process-Time` present. | PASS |
| W09 | `GET /trips?origin=Pune&destination=Goa` → 200; total 4, IDs `[42,43,44,45]`. | PASS |
| W10 | `GET /trips?max_fare=600` → 200; total 12; first-page IDs `[5,8,9,10,22,23,24,25,27,28]`. | PASS |
| W11 | `GET /trips?origin=pune&destination=goa&max_fare=800` → 200; total 2, IDs `[42,43]`. | PASS |
| W12 | `GET /trips?page=2&limit=15` → 200; total 40; IDs `[20,22,23,24,25,27,28,29,30,32,33,34,35,37,38]`. | PASS |
| W13 | `GET /trips?max_fare=0` → 422; `GET /trips?limit=51` → 422. | PASS |
| W14 | `GET /trips/22` → 200; Pune–Mumbai, `2026-12-01 18:00:00`, AC Seater, INR 280, 35 seats. `GET /trips/999` → 404. | PASS |
| W15 | Passenger `GET /operator/summary` → 403. | PASS |
| W16 | Operator `GET /operator/summary` → 200; revenue INR 182705; confirmed 62, cancelled 18, held 14, completed 16; busiest route Goa to Mumbai, 38 seats. | PASS |
| W17 | Operator `POST /operator/release-stale-holds` → 200; first response released 12 IDs `[8,11,14,25,28,58,63,78,104,105,106,107]`; repeat → 200, released 0, no IDs. | PASS |
| W18 | Summary after release → 200; revenue INR 182705; confirmed 62, cancelled 30, held 2, completed 16; Goa to Mumbai, 34 seats. | PASS |
| W19 | Passenger `POST /bookings` with `{"trip_id":22,"seats":3}` → 201; booking 111, passenger 5, amount INR 840, held, created `2026-12-01 09:00:00`. Trip 22 seats fell to 32. The expected `booking 111: new booking created` entry was found in the isolated notification log. | PASS |
| W20 | Invalid bookings: seats 0 → 422; seats 7 → 422; trip 999 → 404; departed trip 1 → 400; operator role → 403; no token → 401. | PASS |
| W21 | Four six-seat bookings on trip 15 → 201 each, IDs 112–115, INR 8940 each; seats left 0; next booking → 400. | PASS |
| W22 | Another passenger paying booking 111 → 403; owner payment → 200 and confirmed; repeat payment → 400. Isolated ledger charge for booking 111: INR 840. | PASS |
| W23 | Operator summary → 200; revenue INR 183545; confirmed 63, cancelled 30, held 6, completed 16; Bengaluru to Hyderabad, 47 seats. | PASS |
| W24 | Passenger lifecycle update → 403; completing before boarding → 400; invalid status value → 422; conductor boarded → 200; repeated boarded → 400; completed → 200; cancellation after completion → 400. | PASS |
| W25 | Seeded cancellation responses: booking 3 → 200/refund INR 740; booking 18 → 200/INR 2034; booking 1 → 200/INR 0, repeat → 400; held booking 6 → 200/INR 0; wrong owner booking 2 → 403. The per-booking ledger absence for held booking 6 was **NOT TESTED** separately. | PASS for recorded API assertions; ledger sub-check NOT TESTED |
| W26 | Operator `GET /bookings?status=held` → 200; total 5, IDs `[38,112,113,114,115]`. | PASS |
| W27 | Passenger `GET /bookings` → 200; total 15, first IDs `[22,27,28,35,41,62,72,82,91,106]`; conductor → 403; operator → 200, total 115. | PASS |
| W28 | Final summary → 200; revenue INR 180771; confirmed 59, cancelled 34, completed 17, held 5; Bengaluru to Hyderabad, 45 seats. Isolated ledger: 105 rows, 14 refunds. | PASS |

### Additional backend verification

| Check | Actual evidence | Result |
|---|---|---|
| CORS allowed origin | `OPTIONS /bookings`, Origin `http://localhost:5500` → HTTP 200; `Access-Control-Allow-Origin: http://localhost:5500`; POST allowed. | PASS |
| CORS disallowed origin | `OPTIONS /bookings`, Origin `http://evil.test` → HTTP 400; no `Access-Control-Allow-Origin` header. | PASS |
| JWT payload tampering | Modified JWT payload sent to `GET /auth/me` → 401. | PASS |
| JWT signature tampering | Modified JWT signature sent to `GET /auth/me` → 401. | PASS |
| Middleware | Normal responses included `X-Process-Time`. Captured request log included `GET /auth/me 200`; the tested log output did not contain the bearer token or password. | PASS |
| Background notification | W19 found the booking notification after the response in the temporary working directory; the temporary log was removed after the original full run. | PASS |
| Server-side authorization | Passenger/operator/conductor restrictions were exercised through API requests; see W15, W20, W24, and W27. | PASS |

### Historical assignment checks

| Requirement group | Evidence available | Status |
|---|---|---|
| F1–F10 | The previous README recorded all ten frontend checks complete, with F9–F10 verified through authenticated API requests. Individual request/response evidence is not available here; re-verification is **NOT TESTED**. | Historical PASS; details NOT TESTED |
| C1–C4 | The previous README recorded algorithm and runtime checks as passed, but did not include their inputs, outputs, or individual mappings. Re-verification is **NOT TESTED**. | Historical PASS; details NOT TESTED |

### Seed and SQL reports

On 2026-12-09, `load_seed.py` was run against a separate temporary SQLite database outside the project. Its `DATABASE_URL` was confirmed to target that temporary database before execution. The loader reported:

```text
loaded: users=20 routes=10 trips=50 bookings=110 ledger=102
```

All five SELECT queries from `sql/reports.sql` were then executed against that database in read-only mode. The counts matched, and each actual R1–R5 output exactly matched the corresponding output below. The temporary database was removed after verification; the existing project database was not used.

#### R1 — Booking Summary for Every Route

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

#### R2 — Bus Types with Revenue Greater Than 60000

```text
('AC Seater', 67750)
('AC Sleeper', 70000)
```

#### R3 — Trips Without Any Booking

```text
(13, 'Bengaluru', 'Hyderabad', 0)
(17, 'Hyderabad', 'Bengaluru', 0)
(20, 'Hyderabad', 'Bengaluru', 0)
(50, 'Hyderabad', 'Pune', 0)
```

#### R3 Interpretation

An INNER JOIN returns 46 trips because 46 of the 50 trips have at least one booking. With a LEFT JOIN, `COUNT(*)` counts the NULL-extended row for an unbooked trip; `COUNT(b.id)` correctly returns zero.

#### R4 — Held Bookings Created Before 2026-12-01 08:45:00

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

#### R5 — Ledger Summary by Entry Type

```text
('charge', 90, 195670)
('refund', 12, 12965)
```

Net ledger amount: `182705 INR`.

The SQL report verification is separate from the frontend, backend walkthrough, and algorithm checks.