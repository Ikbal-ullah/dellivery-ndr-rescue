"""The front door: every request from the internet arrives here first."""

from fastapi import FastAPI

app = FastAPI(title="Dellivery NDR Rescue")


@app.get("/")
def home():
    return {"message": "Hello from Dellivery NDR Rescue"}


@app.get("/health")
def health():
    """The hosting service calls this to check that we are alive."""
    return {"status": "ok"}
