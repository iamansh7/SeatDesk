const searchForm = document.getElementById("search-form");
const originInput = document.getElementById("origin");
const destinationInput = document.getElementById("destination");
const maxFareInput = document.getElementById("max-fare");
const tripList = document.getElementById("trip-list");
const message = document.getElementById("message");

// Show a message in the banner.
// type is "success", "error" or "info". It becomes a CSS class on #message,
// and style.css uses that class to pick the banner colour.
function showMessage(text, type) {
    message.classList.remove("success", "error", "info");
    message.classList.add(type);
    message.textContent = text;
}

// Build the search URL using only non-empty filters
function buildSearchUrl() {
    const params = [];

    const origin = originInput.value.trim();
    const destination = destinationInput.value.trim();
    const maxFare = maxFareInput.value.trim();

    if (origin) {
        params.push(`origin=${encodeURIComponent(origin)}`);
    }

    if (destination) {
        params.push(`destination=${encodeURIComponent(destination)}`);
    }

    if (maxFare) {
        params.push(`max_fare=${encodeURIComponent(maxFare)}`);
    }

    const queryString = params.length > 0
        ? `?${params.join("&")}`
        : "";

    return `/trips${queryString}`;
}

// Display trips as cards
function renderTrips(trips) {
    tripList.replaceChildren();

    if (trips.length === 0) {
        const emptyMessage = document.createElement("p");
        emptyMessage.className = "empty";
        emptyMessage.textContent = "No trips found";
        tripList.appendChild(emptyMessage);
        return;
    }

    trips.forEach((trip) => {
        const card = document.createElement("article");
        card.className = "trip-card";

        // Top row: operator name and bus type badge
        const header = document.createElement("div");
        header.className = "trip-header";

        const operator = document.createElement("p");
        operator.className = "trip-operator";
        operator.textContent = trip.operator;
        header.appendChild(operator);

        const busType = document.createElement("span");
        busType.className = "trip-bus-type";
        busType.textContent = trip.bus_type;
        header.appendChild(busType);

        card.appendChild(header);

        // Route
        const title = document.createElement("h3");
        title.className = "trip-route";
        title.textContent = `${trip.origin} to ${trip.destination}`;
        card.appendChild(title);

        // Departure
        const departure = document.createElement("p");
        departure.className = "trip-departure";
        departure.textContent = trip.departure_at;
        card.appendChild(departure);

        // Bottom row: fare and seats left
        const footer = document.createElement("div");
        footer.className = "trip-footer";

        const fare = document.createElement("p");
        fare.className = "trip-fare";
        fare.textContent = `INR ${trip.fare_inr}`;
        footer.appendChild(fare);

        const seats = document.createElement("p");
        seats.className = "trip-seats";
        seats.textContent = `${trip.seats_left} seats left`;

        // Warn visually when 5 or fewer seats remain
        if (trip.seats_left <= 5) {
            seats.classList.add("low-seats");
        }

        footer.appendChild(seats);

        card.appendChild(footer);

       // Book button (the click is handled by event delegation below)
const bookButton = document.createElement("button");
bookButton.type = "button";
bookButton.className = "book-btn";
bookButton.dataset.tripId = trip.id;
bookButton.textContent = "Book seat";
card.appendChild(bookButton);

tripList.appendChild(card);
});
}
// Load trips from the backend
function loadTrips(updateMessage = true) {
    if (updateMessage) {
        showMessage("Searching trips...", "info");
    }

    return apiGet(buildSearchUrl())
        .then((response) => response.json())
        .then((data) => {
            renderTrips(data.items);

            if (updateMessage) {
                showMessage(`${data.total} trips found`, "info");
            }

            return data;
        })
        .catch(() => {
            if (updateMessage) {
                showMessage("Could not reach SeatDesk", "error");
            }
        });
}

// Search form submission
searchForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const maxFare = maxFareInput.value.trim();

    if (
        maxFare &&
        (!Number.isInteger(Number(maxFare)) || Number(maxFare) <= 0)
    ) {
        showMessage("Max fare must be a positive whole number", "error");
        return;
    }

    loadTrips();
});

// Load trips when the page opens
loadTrips();



// Login functionality
const loginForm = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");

loginForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const email = emailInput.value.trim();
    const password = passwordInput.value;

    apiPost("/auth/login", {
        email: email,
        password: password
    })
        .then((response) => {
            return response.json().then((data) => {
                if (!response.ok) {
                    throw new Error(data.detail || "Login failed");
                }

                localStorage.setItem("seatdesk_token", data.access_token);
                showMessage(`Logged in as ${email}`, "success");
            });
        })
        .catch((error) => {
            showMessage(error.message, "error");
        });
});



// Booking functionality using event delegation
tripList.addEventListener("click", (event) => {
    const button = event.target.closest(".book-btn");

    if (!button || !tripList.contains(button)) {
        return;
    }

    const token = localStorage.getItem("seatdesk_token");

    if (!token) {
        showMessage("Please log in first", "error");
        return;
    }

    const tripId = Number(button.dataset.tripId);

    apiPost(
        "/bookings",
        {
            trip_id: tripId,
            seats: 1
        },
        token
    )
        .then((response) => {
            return response.json().then((data) => {
                if (response.status !== 201) {
                    throw new Error(data.detail || "Booking failed");
                }

                const bookingMessage =
                    `Seat held: booking #${data.id}, INR ${data.amount_inr}`;

                // Refresh trip cards without changing the message
                return loadTrips(false).then(() => {
                    showMessage(bookingMessage, "success");
                });
            });
        })
        .catch((error) => {
            showMessage(error.message, "error");
        });
});``