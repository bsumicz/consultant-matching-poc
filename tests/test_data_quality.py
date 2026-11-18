import pytest

from test_data_files import get_mentoring_requests


EXPECTED_WEIGHT_KEYS = {
    "téma_kompetencia",
    "nyelv",
    "gyakoriság",
    "szakterületi_preferencia",
}


def test_every_mentoring_request_has_weights():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")

        assert "súlyok" in request, (
            f"Mentoring request {request_id} is missing the súlyok object."
        )


def test_mentoring_request_weights_have_exactly_expected_keys():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")
        weights = request.get("súlyok")

        assert isinstance(weights, dict), (
            f"Mentoring request {request_id} must have súlyok as an object."
        )
        assert set(weights) == EXPECTED_WEIGHT_KEYS, (
            f"Mentoring request {request_id} has unexpected súlyok keys: "
            f"{set(weights)}."
        )


def test_mentoring_request_weights_sum_to_one():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")
        weights = request.get("súlyok", {})

        assert sum(weights.values()) == pytest.approx(1.0), (
            f"Mentoring request {request_id} has súlyok total "
            f"{sum(weights.values())}, expected 1.0."
        )


def test_contact_method_is_absent_from_mentoring_request():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")

        assert "kapcsolattartási_forma" not in request, (
            f"Mentoring request {request_id} must not contain "
            "kapcsolattartási_forma at request level."
        )


def test_contact_method_is_absent_from_mentoring_request_weights():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")
        weights = request.get("súlyok", {})

        assert "kapcsolattartási_forma" not in weights, (
            f"Mentoring request {request_id} must not contain "
            "kapcsolattartási_forma inside súlyok."
        )


def test_mentoring_request_domain_preference_remains_free_text():
    for request in get_mentoring_requests():
        request_id = request.get("id", "<missing id>")

        assert isinstance(request.get("szakterületi_preferencia"), str), (
            f"Mentoring request {request_id} must keep "
            "szakterületi_preferencia as a free-text string."
        )
