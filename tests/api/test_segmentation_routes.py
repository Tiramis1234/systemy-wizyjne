from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

CIEN = "data/samples/cien.png"
RED_HSV = {"h_min": 170, "h_max": 10, "s_min": 100, "s_max": 255, "v_min": 50, "v_max": 255}


def load(client: TestClient, path: str = CIEN) -> None:
    assert client.post("/api/image/load", json={"path": path}).status_code == 200


def test_apply_without_image_returns_404(client: TestClient) -> None:
    assert client.post("/api/segmentation/apply", json={}).status_code == 404


def test_apply_returns_steps_percent_and_otsu_threshold(client: TestClient) -> None:
    load(client)

    response = client.post("/api/segmentation/apply", json={})

    assert response.status_code == 200
    body = response.json()
    assert 0 < body["white_percent"] < 100
    assert body["otsu_thresholds"]["first mask"] > 0
    assert body["steps"][0]["name"].startswith("Otsu")
    assert body["width"] == 640 and body["height"] == 420


def test_mask_and_masked_images_are_served_as_png(client: TestClient) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={"first": {"method": "hsv", "hsv": RED_HSV}})

    mask = client.get("/api/segmentation/mask")
    masked = client.get("/api/segmentation/masked")

    assert mask.headers["content-type"] == "image/png"
    decoded = cv2.imdecode(np.frombuffer(mask.content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert decoded.ndim == 2
    assert set(np.unique(decoded)) <= {0, 255}
    assert masked.status_code == 200


def test_params_endpoint_returns_the_last_applied_params(client: TestClient) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={"invert": True})

    assert client.get("/api/segmentation/params").json()["invert"] is True


def test_invalid_params_return_422(client: TestClient) -> None:
    load(client)

    response = client.post("/api/segmentation/apply", json={"first": {"threshold": 300}})

    assert response.status_code == 422
    assert "threshold" in response.json()["detail"]


def test_even_block_size_returns_400_with_message(client: TestClient) -> None:
    load(client)
    params = {"first": {"method": "adaptive", "block_size": 100}}

    response = client.post("/api/segmentation/apply", json=params)

    assert response.status_code == 400
    assert "odd" in response.json()["detail"]


def test_save_mask_writes_a_png(client: TestClient, tmp_path: Path) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={})
    path = tmp_path / "mask.png"

    response = client.post("/api/segmentation/mask/save", json={"path": str(path)})

    assert response.status_code == 200
    saved = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    assert saved.shape == (420, 640)


def test_save_mask_as_jpg_is_refused(client: TestClient, tmp_path: Path) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={})

    response = client.post("/api/segmentation/mask/save", json={"path": str(tmp_path / "m.jpg")})

    assert response.status_code == 400


def test_mask_download_is_an_attachment(client: TestClient) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={})

    response = client.get("/api/segmentation/mask/download")

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]


def test_config_save_then_load(client: TestClient, tmp_path: Path) -> None:
    load(client)
    params = {"first": {"method": "manual", "threshold": 90, "invert": True}, "invert": True}
    client.post("/api/segmentation/apply", json=params)
    path = str(tmp_path / "segment.json")

    client.post("/api/segmentation/config/save", json={"path": path})
    loaded = client.post("/api/segmentation/config/load", json={"path": path})

    assert loaded.status_code == 200
    assert loaded.json()["first"]["threshold"] == 90
    assert loaded.json()["invert"] is True


def test_new_input_clears_the_mask(client: TestClient) -> None:
    load(client)
    client.post("/api/segmentation/apply", json={})

    load(client, "data/samples/bazowy.png")

    assert client.get("/api/segmentation/mask").status_code == 404
