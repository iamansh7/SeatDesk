
import os

from pydantic import ValidationError

from mock_llm import mock_parse_trip_request
from schemas import TripQuery


def extract_trip_query(text: str) -> TripQuery:
    mode = os.getenv("LLM_MODE", "mock").lower()

    if mode == "mock":
        raw_response = mock_parse_trip_request(text)

        if not raw_response:
            raise ValueError("Could not understand the trip request.")

        try:
            return TripQuery.model_validate_json(raw_response)
        except ValidationError as exc:
            raise ValueError("Invalid AI response.") from exc

    raise ValueError(f"Unsupported LLM_MODE: {mode}")
