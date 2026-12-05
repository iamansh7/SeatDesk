
import bcrypt

from db import Base, engine, SessionLocal
from models import User, Route, Trip, Booking, Ledger
import seed_data


def load():
    # Generate the fixed seed data
    data = seed_data.build()

    # Hash the demo password using bcrypt
    password_hash = bcrypt.hashpw(
        data["demo_password"].encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    # Drop existing tables and recreate them
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        # 1. Insert users
        users = [
            User(**user, password_hash=password_hash)
            for user in data["users"]
        ]
        db.add_all(users)
        db.flush()

        # 2. Insert routes
        routes = [Route(**route) for route in data["routes"]]
        db.add_all(routes)
        db.flush()

        # 3. Insert trips
        trips = [Trip(**trip) for trip in data["trips"]]
        db.add_all(trips)
        db.flush()

        # 4. Insert bookings
        bookings = [
            Booking(**booking)
            for booking in data["bookings"]
        ]
        db.add_all(bookings)
        db.flush()

        # 5. Insert ledger entries
        ledger = [
            Ledger(id=index, **entry)
            for index, entry in enumerate(data["ledger"], start=1)
        ]
        db.add_all(ledger)

        db.commit()

    print(
        f"loaded: users={len(data['users'])} "
        f"routes={len(data['routes'])} "
        f"trips={len(data['trips'])} "
        f"bookings={len(data['bookings'])} "
        f"ledger={len(data['ledger'])}"
    )


if __name__ == "__main__":
    load()
