from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient


def load_sample(client: TestClient, path: Path) -> None:
    client.post("/api/image/load", json={"path": str(path)})


def result_image(client: TestClient) -> np.ndarray:
    data = client.get("/api/workspace/result").content
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)


def test_apply_tone_lists_the_step(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    response = client.post("/api/pipeline/apply", json={"tone": {"gamma": 0.5}})

    assert response.status_code == 200
    assert response.json()["steps"][0]["name"].startswith("tone correction")


@pytest.mark.parametrize("gamma", [0, -1, ""])
def test_invalid_gamma_gives_readable_message_and_keeps_the_result(
    client: TestClient, sample_image_path: Path, gamma: float | str
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"tone": {"brightness": 40}})
    before = result_image(client)

    response = client.post("/api/pipeline/apply", json={"tone": {"gamma": gamma}})

    assert response.status_code == 422
    assert response.json()["detail"].startswith("tone.gamma:")
    assert np.array_equal(result_image(client), before)
    assert client.get("/api/pipeline/params").json()["tone"]["brightness"] == 40


def test_changing_parameters_does_not_change_the_input(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    original = client.get("/api/workspace/input").content

    for gamma in (0.2, 3, 1):
        client.post("/api/pipeline/apply", json={"tone": {"gamma": gamma, "brightness": 30}})

    assert client.get("/api/workspace/input").content == original
