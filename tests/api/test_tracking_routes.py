import json
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.sources import camera_source
from tests.sources.test_camera_source import FakeCapture

LOCALHOST = "127.0.0.1"
RECEIVE_TIMEOUT_S = 2.0


@pytest.fixture
def camera(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """An opened fake camera: 64 x 48 frames filled with gray level 77."""
    FakeCapture.instances = []
    monkeypatch.setattr(camera_source, "VideoCapture", FakeCapture)
    client.post("/api/camera/open", json={"index": 0})


@pytest.fixture
def game() -> Iterator[socket.socket]:
    """Plays the game: a UDP socket on a free port chosen by the system."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((LOCALHOST, 0))
        sock.settimeout(RECEIVE_TIMEOUT_S)
        yield sock


def test_default_params_describe_an_eight_by_eight_grid(client: TestClient) -> None:
    body = client.get("/api/tracking/params").json()

    assert body["grid_size"] == 8
    assert body["mirror"] is True
    assert body["hsv_range"]["h_min"] == 100


def test_params_can_be_changed(client: TestClient) -> None:
    params = client.get("/api/tracking/params").json()
    params["min_area"] = 120

    response = client.put("/api/tracking/params", json=params)

    assert response.status_code == 200
    assert client.get("/api/tracking/params").json()["min_area"] == 120


def test_invalid_params_are_rejected_with_a_message(client: TestClient) -> None:
    response = client.put("/api/tracking/params", json={"hsv_range": {"h_min": 200}})

    assert response.status_code == 422
    assert "hsv_range.h_min" in response.json()["detail"]


def test_status_before_start_is_idle(client: TestClient) -> None:
    body = client.get("/api/tracking/status").json()

    assert body["running"] is False
    assert body["packets_sent"] == 0
    assert body["position"] is None


def test_frame_without_a_camera_returns_404(client: TestClient) -> None:
    response = client.get("/api/tracking/frame")

    assert response.status_code == 404
    assert "No camera" in response.json()["detail"]


@pytest.mark.parametrize("view", ["overlay", "mask"])
def test_preview_frame_is_available_before_start(
    client: TestClient, camera: None, view: str
) -> None:
    response = client.get("/api/tracking/frame", params={"view": view})

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_preview_explains_that_the_marker_is_not_visible(client: TestClient, camera: None) -> None:
    client.get("/api/tracking/frame")

    body = client.get("/api/tracking/status").json()

    assert body["running"] is False
    assert body["position"] is None
    assert "not visible" in body["explanation"]


def test_picking_a_color_sets_the_range_and_finds_the_marker(
    client: TestClient, camera: None
) -> None:
    # The fake frame is uniformly gray (H = 0, S = 0, V = 77), so after picking
    # its color the whole 64 x 48 frame is the marker, centered in cell (3, 3).
    params = client.get("/api/tracking/params").json()
    params["min_area"] = 50
    client.put("/api/tracking/params", json=params)

    picked = client.post("/api/tracking/pick", json={"x": 10, "y": 10})
    client.get("/api/tracking/frame")
    status = client.get("/api/tracking/status").json()

    assert picked.status_code == 200
    assert picked.json()["hsv_range"]["v_min"] == 17
    assert picked.json()["hsv_range"]["v_max"] == 137
    assert status["cell"] == {"col": 3, "row": 3}
    assert status["position"] == {"u": 0.4375, "v": 0.4375}
    assert status["command"] == "STOP"


def test_picking_outside_the_frame_returns_400(client: TestClient, camera: None) -> None:
    response = client.post("/api/tracking/pick", json={"x": 500, "y": 10})

    assert response.status_code == 400
    assert "outside" in response.json()["detail"]


def test_start_without_a_camera_returns_404(client: TestClient) -> None:
    response = client.post("/api/tracking/start", json={})

    assert response.status_code == 404


def test_start_sends_packets_to_the_given_port(
    client: TestClient, camera: None, game: socket.socket
) -> None:
    port = game.getsockname()[1]

    started = client.post("/api/tracking/start", json={"port": port})
    data, _ = game.recvfrom(2048)
    client.post("/api/tracking/stop")

    assert started.json()["running"] is True
    assert started.json()["port"] == port
    # The gray fake frame has no blue marker, so the game is told "not visible".
    assert json.loads(data) == {"u": None, "v": None}


def test_stop_ends_the_tracking(client: TestClient, camera: None, game: socket.socket) -> None:
    client.post("/api/tracking/start", json={"port": game.getsockname()[1]})
    game.recvfrom(2048)

    stopped = client.post("/api/tracking/stop")

    assert stopped.json()["running"] is False
    assert stopped.json()["packets_sent"] >= 1


def test_invalid_port_is_rejected(client: TestClient, camera: None) -> None:
    response = client.post("/api/tracking/start", json={"port": 70000})

    assert response.status_code == 422
    assert "port" in response.json()["detail"]


def test_closing_the_camera_stops_the_tracking(
    client: TestClient, camera: None, game: socket.socket
) -> None:
    client.post("/api/tracking/start", json={"port": game.getsockname()[1]})
    game.recvfrom(2048)

    client.post("/api/camera/close")

    assert client.get("/api/tracking/status").json()["running"] is False


def test_saved_params_can_be_loaded_back(client: TestClient, tmp_path: Path) -> None:
    path = str(tmp_path / "marker.json")
    params = client.get("/api/tracking/params").json()
    params["min_area"] = 150
    params["hsv_range"]["h_min"] = 95
    client.put("/api/tracking/params", json=params)

    saved = client.post("/api/tracking/config/save", json={"path": path})
    client.put("/api/tracking/params", json={})  # back to the defaults
    loaded = client.post("/api/tracking/config/load", json={"path": path})

    assert saved.json() == {"path": path}
    assert loaded.json()["min_area"] == 150
    assert client.get("/api/tracking/params").json()["hsv_range"]["h_min"] == 95


def test_loading_an_invalid_marker_file_returns_400(client: TestClient, tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"grid_size": 0}', encoding="utf-8")

    response = client.post("/api/tracking/config/load", json={"path": str(path)})

    assert response.status_code == 400
    assert "grid_size" in response.json()["detail"]
    assert client.get("/api/tracking/params").json()["grid_size"] == 8


def test_loading_a_missing_marker_file_returns_404(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/tracking/config/load", json={"path": str(tmp_path / "no.json")})

    assert response.status_code == 404


def test_shipped_blue_marker_config_is_valid(client: TestClient) -> None:
    response = client.post("/api/tracking/config/load", json={"path": "config/marker_blue.json"})

    assert response.status_code == 200
    assert response.json()["grid_size"] == 8
