# Docker Guide - Git Mutation Scanner

This guide explains how to use Git Mutation Scanner with Docker.

## Quick Start

### Running with Docker

```bash
# Clone the repository
git clone https://github.com/your-username/git-mutation-scanner.git
cd git-mutation-scanner

# Build the image
docker build -t git-mutation-scanner .

# Run the CLI
docker run --rm git-mutation-scanner scan /app/data/my-repo

# Run the API server
docker run -d -p 8000:8000 --name git-mutation-api git-mutation-scanner
```

### Running with Docker Compose

```bash
# Start the API service
docker-compose up -d

# Check health
docker-compose ps

# View logs
docker-compose logs -f

# Stop the service
docker-compose down
```

## Usage Examples

### Scanning a Local Repository

```bash
# Mount your repository and scan it
docker run --rm \
  -v /path/to/your/repo:/app/repo:ro \
  git-mutation-scanner scan /app/repo --output-format json

# Scan with custom settings
docker run --rm \
  -v /path/to/your/repo:/app/repo:ro \
  git-mutation-scanner scan /app/repo \
    --depth 100 \
    --hotspot-threshold 3.0 \
    --output-format html \
    --verbose
```

### Using the Web API

```bash
# Start the API server
docker run -d \
  -p 8000:8000 \
  --name git-mutation-api \
  git-mutation-scanner

# Check health
curl http://localhost:8000/healthz

# Analyze a repository
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"repo_path": "/app/data/my-repo", "include_hotspots": true}'

# Get task status
curl http://localhost:8000/status/{task_id}

# Get results
curl http://localhost:8000/results/{task_id}
```

### API Only Container

Use the dedicated API image for a smaller footprint:

```bash
docker build -f Dockerfile.api -t git-mutation-api .

# Or with compose
docker-compose up -d git-mutation-api

# Access API docs
open http://localhost:8000/docs
```

## Docker Compose Services

### `git-mutation-scanner` (Default)
- Full CLI and API together
- Uses main Dockerfile
- Port: 8000

### `git-mutation-api` (API-Only)
- Minimal API-only container
- Uses Dockerfile.api
- Smaller image size

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PYTHONUNBUFFERED` | `1` | Disable Python output buffering |
| `API_HOST` | `0.0.0.0` | API host to bind to |
| `API_PORT` | `8000` | API port to listen on |

## Volumes

| Mount Point | Description |
|-------------|-------------|
| `/app/data` | Data directory (read-only) |
| `/app/repo` | Repository mount point |

## Building Custom Images

```bash
# Build with specific Python version
docker build -t git-mutation-scanner:3.10 -f Dockerfile . --build-arg PYTHON_VERSION=3.10

# Build with cache (faster rebuilds)
docker build --cache-from=git-mutation-scanner:latest -t git-mutation-scanner:latest .

# Multi-stage build produces smaller image
du -sh git-mutation-scanner     # ~500MB
du -sh git-mutation-scanner:api # ~300MB (API only)
```

## Troubleshooting

### Permission Denied

```bash
# Run as root temporarily for testing
docker run --rm -u root git-mutation-scanner scan /app/data

# Or fix permissions on mounted volumes
chown -R 1000:1000 /path/to/your/repo
```

### Container Won't Start

```bash
# Check logs
docker logs git-mutation-api

# Check health
docker inspect --format='{{.State.Health.Status}}' git-mutation-api
```

### Port Already in Use

```bash
# Change the port mapping
docker run -d -p 8080:8000 git-mutation-scanner

# Or use docker-compose with custom port
# In docker-compose.yml:
ports:
  - "8080:8000"
```

## Performance Tips

1. **Use multi-stage builds** - The final image only contains runtime dependencies
2. **Layer caching** - Dependencies are cached separately from application code
3. **Lean base image** - Uses `python:3.11-slim` for smaller footprint
4. **Non-root user** - Better security with `appuser:appgroup`
5. **Health checks** - Built-in container health monitoring

## Dockerfile Stages

| Stage | Purpose | Size |
|-------|---------|------|
| `builder` | Install dependencies | ~1.2GB |
| `runtime` | Production image | ~500MB |
| `api` | API-only runtime | ~300MB |

## Production Considerations

- Always use non-root users in production
- Mount volumes for persistent data
- Configure health checks for orchestration
- Use environment variables for configuration
- consider using secrets for sensitive data

## License

MIT License - see LICENSE file for details
