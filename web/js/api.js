
const API_HOST = window.location.hostname || "127.0.0.1";

const API_BASE_URL = `http://${API_HOST}:8000`;

function apiGet(path) {
    return fetch(`${API_BASE_URL}${path}`);
}

function apiPost(path, data, token = null) {
    const headers = {
        "Content-Type": "application/json"
    };

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    return fetch(`${API_BASE_URL}${path}`, {
        method: "POST",
        headers: headers,
        body: JSON.stringify(data)
    });
}
