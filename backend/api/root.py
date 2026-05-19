from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def read_root():
    """Returns a greeting message confirming the AquaSense AI service is reachable."""
    return {"message": "Hello, AquaSense AI"}


@app.get("/health")
def health_check():
    """Returns a simple health check response for uptime monitoring."""
    return {"status": "ok"}


@app.get("/items/{item_id}")
def read_item(item_id: int, q: str | None = None):
    """Returns an item by its ID, with an optional query string parameter."""
    return {"item_id": item_id, "q": q}
