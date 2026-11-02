from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient


def load_sample(client: TestClient, path: Path) -> None:
    client.post("/api/image/load", json={"path": str(path)})


def test_description_lists_all_channels(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    response = client.get("/api/channels/input")

    assert response.status_code == 200
    assert [item["channel"] for item in response.json()] == ["gray", "b", "g", "r", "h", "s", "v"]


def test_channel_preview_is_a_one_channel_png(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    response = client.get("/api/channels/input/h")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    preview = cv2.imdecode(np.frombuffer(response.content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert preview.ndim == 2
    assert preview.shape == (420, 640)


def test_result_channels_follow_the_result(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"grayscale": True})

    response = client.get("/api/channels/result")

    assert [item["channel"] for item in response.json()] == ["gray"]
    assert len(client.get("/api/channels/input").json()) == 7


def test_color_channel_of_gray_result_gives_readable_message(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"grayscale": True})

    response = client.get("/api/channels/result/h")

    assert response.status_code == 400
    assert "one channel" in response.json()["detail"]


def test_without_image_gives_readable_message(client: TestClient) -> None:
    response = client.get("/api/channels/input")

    assert response.status_code == 404
    assert "No input image" in response.json()["detail"]
