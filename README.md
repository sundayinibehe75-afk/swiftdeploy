# SwiftDeploy

A declarative CLI tool that generates Nginx and Docker Compose configurations from a single `manifest.yaml` and manages the full container lifecycle.

## Prerequisites

- Docker Desktop (with `docker-compose` available)
- Python 3.12+
- Python venv module: `sudo apt install python3.12-venv`

## Setup

1. Clone the repo and enter the directory
2. Create and activate virtual environment:
   `python3 -m venv venv && source venv/bin/activate`
3. Install dependencies: `pip install pyyaml`
4. Build the app image: `docker build -t swift-deploy-1-node:latest .`
5. Make the CLI executable: `chmod +x swiftdeploy`

## Subcommands

### init
Parses manifest.yaml and generates generated/nginx.conf and generated/docker-compose.yml.

    ./swiftdeploy init

### validate
Runs 5 pre-flight checks before deploying:
1. manifest.yaml exists and is valid YAML
2. All required fields are present and non-empty
3. The Docker image exists locally
4. The Nginx port is not already bound
5. The generated nginx.conf is syntactically valid

    ./swiftdeploy validate

### deploy
Runs init, brings up the full stack, and waits up to 60 seconds for health checks to pass.

    ./swiftdeploy deploy

### promote
Switches the deployment mode between stable and canary.
Updates manifest.yaml, regenerates configs, restarts only the app container.

    ./swiftdeploy promote canary
    ./swiftdeploy promote stable

In canary mode, every response includes an X-Mode: canary header and the /chaos endpoint is activated.

### teardown
Stops and removes all containers, networks, and volumes.

    ./swiftdeploy teardown
    ./swiftdeploy teardown --clean

## Project Structure

    swiftdeploy/
    |-- manifest.yaml               # Single source of truth
    |-- swiftdeploy                 # CLI tool
    |-- Dockerfile                  # Builds the API service image
    |-- app/
    |   |-- main.py                 # FastAPI service
    |   +-- requirements.txt
    |-- templates/
    |   |-- nginx.conf.tmpl
    |   +-- docker-compose.yml.tmpl
    |-- generated/                  # Auto-generated, do not edit
    +-- README.md

## API Endpoints

- GET /        Welcome message with mode, version, timestamp
- GET /healthz Liveness check with uptime in seconds
- POST /chaos  Simulate degraded behaviour (canary mode only)

## Chaos Endpoint (canary mode only)

Slow:    curl -X POST http://localhost:8080/chaos -H "Content-Type: application/json" -d '{"mode":"slow","duration":3}'
Error:   curl -X POST http://localhost:8080/chaos -H "Content-Type: application/json" -d '{"mode":"error","rate":0.5}'
Recover: curl -X POST http://localhost:8080/chaos -H "Content-Type: application/json" -d '{"mode":"recover"}'

## Successful Startup

After running ./swiftdeploy deploy you should see:

    [+] Running 4/4
    Network generated_swiftdeploy-net  Created
    Volume generated_app-logs          Created
    Container generated-app-1          Healthy
    Container generated-nginx-1        Started
    ==> Stack is up and healthy.

Verify with:
    curl http://localhost:8080/
    curl http://localhost:8080/healthz
