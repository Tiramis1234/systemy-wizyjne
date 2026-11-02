from pathlib import Path

from fastapi.testclient import TestClient


def test_save_then_load_returns_the_same_params(client: TestClient, tmp_path: Path) -> None:
    path = str(tmp_path / "geometry.json")
    params = {"quarter_turn": 270, "background": "#00ff00", "translation": {"dx": 5, "dy": -3}}
    client.post("/api/image/load", json={"path": "data/samples/obraz_testowy.png"})
    client.post("/api/pipeline/apply", json=params)

    saved = client.post("/api/config/save", json={"path": path})
    loaded = client.post("/api/config/load", json={"path": path})

    assert saved.status_code == 200
    assert loaded.status_code == 200
    body = loaded.json()
    assert body["quarter_turn"] == 270
    assert body["translation"] == {"dx": 5, "dy": -3}


def test_load_invalid_file_returns_400_with_message(client: TestClient, tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"scale": {"factor": 0}}', encoding="utf-8")

    response = client.post("/api/config/load", json={"path": str(path)})

    assert response.status_code == 400
    assert "scale.factor" in response.json()["detail"]


def test_load_missing_file_returns_404(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/config/load", json={"path": str(tmp_path / "none.json")})

    assert response.status_code == 404
