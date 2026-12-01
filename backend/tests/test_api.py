import time

from fastapi.testclient import TestClient

from backend.config import get_settings


def test_health_and_offline_run(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTFORGE_MODE", "offline")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    get_settings.cache_clear()
    from backend.main import app

    with TestClient(app) as client:
        assert client.get("/api/health").json()["mode"] == "offline"
        sid = client.post("/api/research", json={"question": "How do multi-agent AI systems improve research quality?"}).json()["id"]
        for _ in range(50):
            if client.get(f"/api/research/{sid}").json()["session"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        assert client.get(f"/api/research/{sid}").json()["session"]["status"] == "completed"
        assert client.get(f"/api/research/{sid}/report").status_code == 200
        assert client.get(f"/api/research/{sid}/graph").json()["nodes"]
        assert client.delete(f"/api/research/{sid}").status_code == 501  # owner: Melike, AF-04
    get_settings.cache_clear()
