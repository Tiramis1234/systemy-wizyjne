from pathlib import Path

from fastapi.testclient import TestClient


def load_sample(client: TestClient, path: Path) -> None:
    client.post("/api/image/load", json={"path": str(path)})


def test_input_and_result_are_equal_before_any_correction(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)

    body = client.get("/api/histograms").json()

    assert body["input"] == body["result"]
    assert list(body["input"]["histograms"]) == ["gray", "b", "g", "r"]
    assert len(body["input"]["histograms"]["gray"]) == 256
    assert body["bins"] == 256


def test_result_changes_after_correction_and_input_does_not(
    client: TestClient, sample_image_path: Path
) -> None:
    load_sample(client, sample_image_path)
    before = client.get("/api/histograms").json()

    client.post("/api/pipeline/apply", json={"tone": {"brightness": 255}})
    after = client.get("/api/histograms").json()

    assert after["input"] == before["input"]
    assert after["result"]["stats"]["white_percent"] == 100
    assert after["result"]["stats"]["mean"] == 255


def test_scale_is_shared_by_input_and_result(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)

    client.post("/api/pipeline/apply", json={"tone": {"brightness": 255}})
    body = client.get("/api/histograms").json()

    # Everything lands in one bin of the result, so that bar sets the scale for both.
    assert body["y_max"] == 100


def test_reset_restores_the_result_histograms(client: TestClient, sample_image_path: Path) -> None:
    load_sample(client, sample_image_path)
    client.post("/api/pipeline/apply", json={"tone": {"gamma": 0.3, "brightness": 50}})

    client.post("/api/workspace/reset")
    body = client.get("/api/histograms").json()

    assert body["result"] == body["input"]
    tone = client.get("/api/pipeline/params").json()["tone"]
    assert tone == {"gamma": 1.0, "contrast": 1.0, "brightness": 0}


def test_without_image_gives_readable_message(client: TestClient) -> None:
    response = client.get("/api/histograms")

    assert response.status_code == 404
    assert "No input image" in response.json()["detail"]
