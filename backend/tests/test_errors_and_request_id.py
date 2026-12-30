import uuid

from fastapi.testclient import TestClient

from app.main import create_app


def test_unknown_route_returns_problem_json() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/gibt-es-nicht")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["title"] == "Not Found"
    assert "instance" not in body
    assert "/gibt-es-nicht" not in response.text
    assert uuid.UUID(body["request_id"])


def test_validation_error_does_not_echo_input_values() -> None:
    app = create_app()

    @app.get("/_test/{number}")
    async def echo(number: int) -> dict[str, int]:
        return {"number": number}

    with TestClient(app) as client:
        response = client.get("/_test/geheim-12345")

    assert response.status_code == 422
    assert "geheim-12345" not in response.text
    assert response.json()["errors"][0]["loc"] == ["path", "number"]


def test_request_id_is_generated_when_missing() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz")

    request_id = response.headers["X-Request-ID"]
    assert uuid.UUID(request_id)


def test_valid_incoming_request_id_is_kept() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz", headers={"X-Request-ID": "abc-12345_XYZ"})

    assert response.headers["X-Request-ID"] == "abc-12345_XYZ"


def test_unsafe_incoming_request_id_is_replaced() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz", headers={"X-Request-ID": "bad id with spaces"})

    assert response.headers["X-Request-ID"] != "bad id with spaces"
    assert uuid.UUID(response.headers["X-Request-ID"])
