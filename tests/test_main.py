from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_home_says_hello():
    reply = client.get("/")
    assert reply.status_code == 200
    assert reply.json() == {"message": "Hello from Dellivery NDR Rescue"}


def test_health_says_ok():
    reply = client.get("/health")
    assert reply.status_code == 200
    assert reply.json() == {"status": "ok"}
