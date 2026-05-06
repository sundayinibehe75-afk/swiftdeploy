import os
import time
import random
import asyncio
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    Counter, Histogram, Gauge,
    generate_latest, CONTENT_TYPE_LATEST,
    REGISTRY
)

app = FastAPI()

# App startup time for uptime calculation
START_TIME = time.time()

# Current mode from environment variable
MODE = os.getenv("MODE", "stable")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
APP_PORT = int(os.getenv("APP_PORT", "3000"))

# Chaos state - shared in memory
chaos_state = {
    "mode": None,       # "slow", "error", or None
    "duration": 0,      # for slow mode
    "rate": 0.0,        # for error mode
    "active_until": 0   # timestamp when slow chaos expires
}

# ── Prometheus metrics ────────────────────────────────────────────────────────

http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status_code"]
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

app_uptime_seconds = Gauge(
    "app_uptime_seconds",
    "Application uptime in seconds"
)

app_mode_gauge = Gauge(
    "app_mode",
    "Current deployment mode: 0=stable, 1=canary"
)

chaos_active_gauge = Gauge(
    "chaos_active",
    "Chaos state: 0=none, 1=slow, 2=error"
)


def get_mode():
    """Read mode dynamically so promote can update it without restart."""
    return os.getenv("MODE", "stable")


def update_state_gauges():
    """Refresh uptime, mode, and chaos gauges."""
    app_uptime_seconds.set(round(time.time() - START_TIME, 2))
    app_mode_gauge.set(1 if get_mode() == "canary" else 0)
    if chaos_state["mode"] == "slow":
        chaos_active_gauge.set(1)
    elif chaos_state["mode"] == "error":
        chaos_active_gauge.set(2)
    else:
        chaos_active_gauge.set(0)


@app.middleware("http")
async def chaos_middleware(request: Request, call_next):
    """Apply chaos effects, record metrics, and add X-Mode header in canary mode."""
    current_mode = get_mode()

    # Apply slow chaos (never affect /metrics or /healthz)
    excluded = {"/metrics", "/healthz"}
    if chaos_state["mode"] == "slow" and request.url.path not in excluded:
        if time.time() < chaos_state["active_until"]:
            await asyncio.sleep(chaos_state["duration"])
        else:
            chaos_state["mode"] = None

    # Apply error chaos (never affect /metrics or /healthz)
    excluded = {"/metrics", "/healthz"}
    if chaos_state["mode"] == "error" and request.url.path not in excluded:
        if random.random() < chaos_state["rate"]:
            response = JSONResponse(
                status_code=500,
                content={"error": "chaos error injection", "mode": current_mode}
            )
            if current_mode == "canary":
                response.headers["X-Mode"] = "canary"
            # Record the injected error
            http_requests_total.labels(
                method=request.method,
                path=request.url.path,
                status_code="500"
            ).inc()
            return response

    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    # Skip recording metrics for the /metrics endpoint itself
    if request.url.path != "/metrics":
        http_requests_total.labels(
            method=request.method,
            path=request.url.path,
            status_code=str(response.status_code)
        ).inc()
        http_request_duration_seconds.labels(
            method=request.method,
            path=request.url.path
        ).observe(duration)

    # Add X-Mode header in canary mode
    if current_mode == "canary":
        response.headers["X-Mode"] = "canary"

    return response


@app.get("/")
async def root():
    current_mode = get_mode()
    return JSONResponse(content={
        "message": "Welcome to SwiftDeploy API",
        "mode": current_mode,
        "version": APP_VERSION,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })


@app.get("/healthz")
async def healthz():
    uptime = round(time.time() - START_TIME, 2)
    return JSONResponse(content={
        "status": "ok",
        "uptime_seconds": uptime
    })


@app.get("/metrics")
async def metrics():
    """Expose Prometheus metrics in text format."""
    update_state_gauges()
    data = generate_latest(REGISTRY)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


@app.post("/chaos")
async def chaos(request: Request):
    current_mode = get_mode()

    # Chaos endpoint only active in canary mode
    if current_mode != "canary":
        return JSONResponse(
            status_code=403,
            content={"error": "chaos endpoint only available in canary mode"}
        )

    body = await request.json()
    mode = body.get("mode")

    if mode == "slow":
        duration = int(body.get("duration", 1))
        chaos_state["mode"] = "slow"
        chaos_state["duration"] = duration
        chaos_state["active_until"] = time.time() + 300  # active for 5 minutes
        return JSONResponse(content={
            "message": f"Chaos activated: slow mode for {duration}s per request"
        })

    elif mode == "error":
        rate = float(body.get("rate", 0.5))
        chaos_state["mode"] = "error"
        chaos_state["rate"] = rate
        return JSONResponse(content={
            "message": f"Chaos activated: error mode at {rate*100}% rate"
        })

    elif mode == "recover":
        chaos_state["mode"] = None
        chaos_state["duration"] = 0
        chaos_state["rate"] = 0.0
        chaos_state["active_until"] = 0
        return JSONResponse(content={
            "message": "Chaos cancelled, service recovering"
        })

    else:
        return JSONResponse(
            status_code=400,
            content={"error": f"Unknown chaos mode: {mode}"}
        )
