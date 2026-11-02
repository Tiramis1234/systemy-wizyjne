from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient


def load_sample(client: TestClient, path: Path) -> None:
    client.post("/api/image/load", json={"path": str(path)})


def test_apply_quarter_turn_swaps_result_size(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)  # 640 x 420

    response = client.post("/api/pipeline/apply", json={"quarter_turn": 90})

    assert response.status_code == 200
    body = response.json()
    assert (body["result"]["width"], body["result"]["height"]) == (420, 640)
    assert body["steps"] == [{"name": "quarter turn", "width": 420, "height": 640}]


def test_apply_keeps_input_unchanged(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    client.post("/api/pipeline/apply", json={"quarter_turn": 90})

    assert client.get("/api/workspace/input/info").json()["width"] == 640


def test_params_endpoint_returns_last_applied_params(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"flip": "horizontal"})

    assert client.get("/api/pipeline/params").json()["flip"] == "horizontal"


def test_reset_restores_input_and_default_params(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"quarter_turn": 90, "flip": "both"})

    response = client.post("/api/workspace/reset")

    assert response.json()["width"] == 640
    params = client.get("/api/pipeline/params").json()
    assert params["quarter_turn"] == 0
    assert params["flip"] == "none"


def test_invalid_param_gives_readable_message(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    response = client.post("/api/pipeline/apply", json={"quarter_turn": 45})

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, str)
    assert detail.startswith("quarter_turn:")


def test_apply_without_input_returns_404(client: TestClient) -> None:
    response = client.post("/api/pipeline/apply", json={})

    assert response.status_code == 404


def test_non_positive_factor_gives_readable_message(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)

    response = client.post("/api/pipeline/apply", json={"scale": {"factor": 0}})

    assert response.status_code == 422
    assert response.json()["detail"].startswith("scale.factor:")


def test_too_large_result_returns_400_and_keeps_previous_result(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"quarter_turn": 90})

    response = client.post("/api/pipeline/apply", json={"scale": {"factor": 20}})

    assert response.status_code == 400
    assert "limit" in response.json()["detail"]
    # The interface stays usable: the last good result and parameters are kept.
    assert client.get("/api/workspace/result/info").json()["width"] == 420
    assert client.get("/api/pipeline/params").json()["quarter_turn"] == 90


def test_scale_to_size_without_height_returns_400(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)

    response = client.post("/api/pipeline/apply", json={"scale": {"mode": "size", "width": 100}})

    assert response.status_code == 400
    assert "height" in response.json()["detail"]


def test_crop_to_roi(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)
    roi = {"x": 40, "y": 40, "width": 130, "height": 110}

    response = client.post("/api/pipeline/apply", json={"roi": roi})

    assert response.status_code == 200
    result = response.json()["result"]
    assert (result["width"], result["height"]) == (130, 110)


def test_roi_outside_image_returns_400(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)
    roi = {"x": 600, "y": 0, "width": 100, "height": 50}

    response = client.post("/api/pipeline/apply", json={"roi": roi})

    assert response.status_code == 400
    assert "outside" in response.json()["detail"]


def test_reset_removes_roi(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"roi": {"x": 0, "y": 0, "width": 10, "height": 10}})

    response = client.post("/api/workspace/reset")

    assert response.json()["width"] == 640
    assert client.get("/api/pipeline/params").json()["roi"] is None


def test_interpolation_comparison_returns_png_of_target_size(
    client: TestClient, grid_image_path: Path
) -> None:
    load_sample(client, grid_image_path)

    for method in ("nearest", "linear", "area"):
        response = client.get(f"/api/geometry/interpolation/{method}?width=213&height=140")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        image = cv2.imdecode(np.frombuffer(response.content, np.uint8), cv2.IMREAD_UNCHANGED)
        assert image.shape[:2] == (140, 213)


def test_interpolation_comparison_uses_base_not_result(
    client: TestClient, grid_image_path: Path
) -> None:
    load_sample(client, grid_image_path)
    client.post("/api/pipeline/apply", json={"quarter_turn": 90})

    response = client.get("/api/geometry/interpolation/area?width=640&height=420")

    image = cv2.imdecode(np.frombuffer(response.content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert image.shape[:2] == (420, 640)  # same size as base: no scaling, no turn


def test_interpolation_comparison_checks_limits(client: TestClient, grid_image_path: Path) -> None:
    load_sample(client, grid_image_path)

    response = client.get("/api/geometry/interpolation/linear?width=9000&height=100")

    assert response.status_code == 400
    assert "limit" in response.json()["detail"]


def test_interpolation_comparison_rejects_zero_size(
    client: TestClient, grid_image_path: Path
) -> None:
    load_sample(client, grid_image_path)

    response = client.get("/api/geometry/interpolation/linear?width=0&height=100")

    assert response.status_code == 422
    assert response.json()["detail"].startswith("width:")
