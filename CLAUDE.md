# Code Style Guide

## Docstrings

Every function must have a docstring immediately below the `def` or `async def` line.

**Use a single line** when the function's behaviour is fully obvious from its name and return type:

```python
@router.get("/health")
def health() -> dict:
    """Returns a simple liveness response confirming the service is running."""
```

**Use multiple lines** when the function has a non-obvious role, side effects, or conditional behaviour that the name alone doesn't capture:

```python
def enrich_reading(payload: dict) -> dict:
    """
    Runs a simulator reading through all analysis layers and returns an enriched payload.

    Checks compliance, scores for anomalies, feeds the predictor, and appends to
    alert history if any issue is detected. This is the central processing step that
    every data path — REST and WebSocket — passes through before returning to the client.
    """
```

### Rules

- Describe what the function **does and why**, not what its parameters are.
- Do not document parameters inside the main docstring — it adds bloat without adding clarity.
- Use plain, direct language at the same level as the surrounding code. Do not compress meaning with uncommon words.
- API endpoints are the highest priority for docstrings. Route identifiers (`/sensors/latest`, `/scenarios/trigger`) rarely capture the full behaviour, so every endpoint needs one.

---

## Inline Comments

Add a brief comment before any block of code that would surprise or slow down a reader:

```python
# Use elapsed minutes instead of raw Unix timestamps.
# This avoids numerical instability in LinearRegression.
elapsed_minutes = ((raw_times - raw_times[0]) / 60).reshape(-1, 1)
```

Do not comment self-evident code. If the logic is clear from the variable names and structure, leave it uncommented.
