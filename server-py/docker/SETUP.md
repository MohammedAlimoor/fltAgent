# Docker Setup Guide - fltAgent

## Prerequisites

- Ubuntu 22.04+ (or any Linux with Docker support)
- Docker Engine 24+
- At least 4GB RAM free (2GB per project container + server overhead)
- At least 5GB disk space (for flt-base image)

---

## 1. Install Docker

```bash
# Update packages
sudo apt-get update

# Install Docker
sudo apt-get install -y docker.io

# Start and enable Docker service
sudo systemctl start docker
sudo systemctl enable docker

# Verify
docker --version
```

## 2. Docker Permissions

The Python server needs access to Docker socket. Choose ONE method:

### Method A: Add user to docker group (recommended for VPS)

```bash
sudo usermod -aG docker $USER

# IMPORTANT: logout and login again for the group to take effect
# Or reboot the VPS:
sudo reboot
```

### Method B: Socket permissions (quick fix, resets on Docker restart)

```bash
sudo chmod 666 /var/run/docker.sock
```

### Method C: Permanent socket permissions (survives Docker restart)

```bash
# Create systemd override
sudo mkdir -p /etc/systemd/system/docker.socket.d
sudo tee /etc/systemd/system/docker.socket.d/override.conf << 'EOF'
[Socket]
SocketMode=0666
EOF

# Apply
sudo systemctl daemon-reload
sudo systemctl restart docker.socket
sudo systemctl restart docker
```

### Verify permissions

```bash
docker info --format '{{.ServerVersion}}'
# Should print version number without errors
```

---

## 3. Build Base Image

```bash
cd /path/to/fltAgent/server-py

docker build -t flt-base -f docker/Dockerfile.flutter-base docker/
```

This takes 5-10 minutes (downloads Flutter SDK ~1.5GB). Final image ~2.2GB.

### Verify image

```bash
docker images flt-base
# REPOSITORY   TAG       IMAGE ID       CREATED        SIZE
# flt-base     latest    xxxxxxxxxxxx   ...            2.21GB

# Test Flutter inside the image
docker run --rm flt-base flutter --version
```

---

## 4. Server Configuration

Edit `server-py/.env`:

```env
# Docker isolation (per-project containers)
USE_DOCKER=true
DOCKER_BASE_IMAGE=flt-base
DOCKER_MEMORY_LIMIT=2g
DOCKER_CPU_LIMIT=2.0
```

### Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `USE_DOCKER` | `false` | Enable Docker container isolation per project |
| `DOCKER_BASE_IMAGE` | `flt-base` | Docker image name for project containers |
| `DOCKER_MEMORY_LIMIT` | `2g` | Memory limit per container (e.g. `1g`, `2g`, `4g`) |
| `DOCKER_CPU_LIMIT` | `2.0` | CPU limit per container (e.g. `1.0`, `2.0`) |

### VPS Sizing Guide

| VPS RAM | Max Concurrent Projects | DOCKER_MEMORY_LIMIT |
|---|---|---|
| 4GB | 1 | 2g |
| 8GB | 2-3 | 2g |
| 16GB | 5-6 | 2g |
| 32GB | 12-14 | 2g |

---

## 5. Start Server

```bash
cd server-py
.venv/bin/python main.py
```

### Verify Docker mode is active

```bash
curl http://localhost:8000/health
# {"status":"ok","model":"gemini-2.5-flash","docker":true}
#                                            ^^^^^^^^^^^^
```

### Check logs for Docker initialisation

```
Docker daemon v27.x.x reachable
Docker service initialised (image=flt-base)
```

---

## 6. Verify End-to-End

1. Create a project from the webapp
2. Send a message like "Create a simple counter app"
3. Check container was created:

```bash
docker ps --filter "name=flt-"
# CONTAINER ID   IMAGE      COMMAND            NAMES
# xxxxxxxxxxxx   flt-base   "sleep infinity"   flt-a2f9bb64
```

4. Check project files are mounted:

```bash
docker exec flt-<project_id> ls /workspace
# lib  pubspec.yaml  test  ...
```

5. Verify preview works via the webapp preview panel

---

## 7. Management Commands

### List all project containers

```bash
docker ps -a --filter "name=flt-"
```

### Stop a specific project container

```bash
docker rm -f flt-<project_id>
```

### Stop ALL project containers

```bash
docker ps -a --filter "name=flt-" -q | xargs -r docker rm -f
```

### View container logs/resource usage

```bash
docker stats --filter "name=flt-" --no-stream
```

### Shell into a project container (debugging)

```bash
docker exec -it flt-<project_id> bash
flutter doctor
dart analyze
```

### Rebuild base image (after Flutter SDK update)

```bash
docker build --no-cache --build-arg FLUTTER_VERSION=3.38.0 \
  -t flt-base -f docker/Dockerfile.flutter-base docker/

# Recreate running containers (they use the old image)
docker ps -a --filter "name=flt-" -q | xargs -r docker rm -f
```

---

## 8. VPS Deployment Checklist

```
[ ] Docker installed and running
[ ] Docker permissions configured (Method A or C)
[ ] flt-base image built
[ ] .env configured with USE_DOCKER=true
[ ] Server started and /health returns docker:true
[ ] Firewall: port 8000 open (API)
[ ] Firewall: port 3000 open (webapp)
[ ] Firewall: ports 9100-9999 CLOSED (internal preview, proxied via API)
[ ] Test: create project, send message, verify container created
[ ] Test: web preview works through the proxy
```

---

## Troubleshooting

### "docker: false" in /health

Docker CLI is not accessible from the Python process.
Check: `docker info` from the same user running the server.
Fix: Apply permission Method A or C above, then restart server.

### Container creation fails

Check base image exists: `docker images flt-base`
Check disk space: `df -h`
Check Docker daemon: `sudo systemctl status docker`

### Preview not loading

Container dev server binds to `0.0.0.0` (not localhost).
Check port is exposed: `docker port flt-<project_id>`
Check preview process: `docker exec flt-<project_id> ps aux | grep flutter`

### Slow first build in container

First `flutter create` / `flutter build web` in a new container downloads
Dart dependencies. Subsequent builds are faster due to cached pub packages.
The base image pre-caches Flutter web SDK artifacts via `flutter precache --web`.
