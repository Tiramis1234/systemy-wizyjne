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


def test_equalization_lists_the_step(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    response = client.post("/api/pipeline/apply", json={"equalization": {"method": "clahe"}})

    assert response.status_code == 200
    assert response.json()["steps"][0]["name"].startswith("CLAHE")


@pytest.mark.parametrize(
    "values",
    [{"tile_width": 0}, {"tile_height": -2}, {"tile_width": 33}, {"tile_width": "abc"}],
)
def test_invalid_grid_gives_readable_message(
    client: TestClient, sample_image_path: Path, values: dict
) -> None:
    load_sample(client, sample_image_path)

    response = client.post(
        "/api/pipeline/apply", json={"equalization": {"method": "clahe", **values}}
    )

    assert response.status_code == 422
    assert response.json()["detail"].startswith("equalization.tile_")


def test_grid_larger_than_the_cropped_image_gives_readable_message(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    params = {
        "roi": {"x": 0, "y": 0, "width": 4, "height": 4},
        "equalization": {"method": "clahe"},
    }

    response = client.post("/api/pipeline/apply", json=params)

    assert response.status_code == 400
    assert "larger than the image" in response.json()["detail"]


def test_full_correction_can_be_reset_to_the_input(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    original = client.get("/api/workspace/input").content
    params = {"tone": {"gamma": 0.5, "contrast": 2}, "equalization": {"method": "clahe"}}
    client.post("/api/pipeline/apply", json=params)
    assert client.get("/api/workspace/result").content != original

    response = client.post("/api/workspace/reset")

    assert response.status_code == 200
    assert client.get("/api/workspace/result").content == original
    histograms = client.get("/api/histograms").json()
    assert histograms["result"] == histograms["input"]
    assert client.get("/api/pipeline/params").json()["equalization"]["method"] == "none"


def test_corrected_result_downloads_as_png_and_jpg(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"tone": {"brightness": 40}})

    for image_format in ("png", "jpg"):
        response = client.get(f"/api/workspace/result/download?format={image_format}")
        assert response.status_code == 200
        saved = cv2.imdecode(np.frombuffer(response.content, np.uint8), cv2.IMREAD_COLOR)
        assert saved.shape == (420, 640, 3)


def test_corrected_result_saves_to_a_file(
    client: TestClient, sample_image_path: Path, tmp_path: Path
) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"tone": {"brightness": 40}})
    path = tmp_path / "corrected.png"

    response = client.post("/api/workspace/save", json={"path": str(path)})

    assert response.status_code == 200
    assert np.array_equal(cv2.imread(str(path)), result_image(client))


def test_tone_and_equalization_settings_survive_save_and_load(
    client: TestClient, sample_image_path: Path, tmp_path: Path
) -> None:
    load_sample(client, sample_image_path)
    params = {
        "tone": {"gamma": 0.7, "contrast": 1.5, "brightness": -20},
        "equalization": {"method": "clahe", "clip_limit": 3.5, "tile_width": 4, "tile_height": 6},
    }
    client.post("/api/pipeline/apply", json=params)
    path = tmp_path / "tone.json"

    client.post("/api/config/save", json={"path": str(path)})
    loaded = client.post("/api/config/load", json={"path": str(path)}).json()

    assert loaded["tone"] == params["tone"]
    assert loaded["equalization"] == params["equalization"]


def test_correction_works_on_a_captured_video_frame(
    client: TestClient, sample_video_path: Path
) -> None:
    client.post("/api/video/open", json={"path": str(sample_video_path)})
    client.post("/api/video/capture", json={"index": 50})
    frame = client.get("/api/workspace/input").content

    response = client.post(
        "/api/pipeline/apply",
        json={"tone": {"gamma": 0.5}, "equalization": {"method": "clahe"}},
    )

    assert response.status_code == 200
    assert [step["name"].split(" (")[0] for step in response.json()["steps"]] == [
        "tone correction",
        "CLAHE",
    ]
    assert client.get("/api/channels/result").status_code == 200
    assert client.get("/api/histograms").status_code == 200
    assert client.get("/api/workspace/input").content == frame
