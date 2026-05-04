import os
import time
import random
import asyncio
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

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


def get_mode():
    """Read mode dynamically so promote can update it without restart."""
    return os.getenv("MODE", "stable")


@app.middleware("http")
async def chaos_middleware(request: Request, call_next):
    """Apply chaos effects and add X-Mode header in canary mode."""
    current_mode = get_mode()

    # Apply slow chaos
    if chaos_state["mode"] == "slow":
        if time.time() < chaos_state["active_until"]:
            await asyncio.sleep(chaos_state["duration"])
        else:
            chaos_state["mode"] = None

    # Apply error chaos
    if chaos_state["mode"] == "error":
        if random.random() < chaos_state["rate"]:
            response = JSONResponse(
                status_code=500,
                content={"error": "chaos error injection", "mode": current_mode}
            )
            if current_mode == "canary":
                response.headers["X-Mode"] = "canary"
            return response

    response = await call_next(request)

    # Add X-Mode header in canary mode
    if current_mode == "canary":
        response.headers["X-Mode"] = "canary"

    return response


@app.get("/")
async def root():
    current_mode = get_mode()
    return JSONResponse(content={
        "message": f"Welcome to SwiftDeploy API",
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
