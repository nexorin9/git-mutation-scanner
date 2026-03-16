# Troubleshooting Guide - Git Mutation Scanner

This guide helps you diagnose and resolve common issues with Git Mutation Scanner.

## Table of Contents

- [CLI Issues](#cli-issues)
- [API Issues](#api-issues)
- [Docker Issues](#docker-issues)
- [Repository Analysis Issues](#repository-analysis-issues)
- [Performance Issues](#performance-issues)

---

## CLI Issues

### Error: "Command not found" or "'mutation-scanner' is not recognized"

**Problem:** The CLI command is not available in your PATH.

**Solutions:**
1. Ensure you installed the package:
   ```bash
   pip install -e .
   ```

2. Check your Python path:
   ```bash
   python -m pip show git-mutation-scanner
   ```

3. Use the full Python module path:
   ```bash
   python -m src.cli.main scan /path/to/repo
   ```

---

### Error: "Git is not installed" or "Not a Git repository"

**Problem:** Git is either not installed or the path is not a valid Git repository.

**Solutions:**
1. Verify Git installation:
   ```bash
   git --version
   ```

2. Use the diagnostic command:
   ```bash
   mutation-scanner diagnose --repo /path/to/repo
   ```

3. Initialize a new repository if needed:
   ```bash
   cd /path/to/repo
   git init
   ```

---

## API Issues

### Error: "Connection refused"

**Problem:** The API server is not running.

**Solution:**
Start the API server:
```bash
# As a Python module
python -m uvicorn src.web.api:app --host 0.0.0.0 --port 8000

# Or install uvicorn and run directly
uvicorn src.web.api:app --host 0.0.0.0 --port 8000
```

---

### Error: "Repository path does not exist" (400)

**Problem:** The API cannot access the specified repository path.

**Solutions:**
1. Verify the path exists:
   ```bash
   curl http://localhost:8000/healthz
   ls -la /path/to/repo
   ```

2. Check permissions (especially in Docker):
   ```bash
   # In Docker container, ensure the path is mounted correctly
   docker run -v /host/path:/app/repo ...
   ```

---

### Error: "Task not found" (404)

**Problem:** The task ID is invalid or has expired.

**Solutions:**
1. Check if the task is still running:
   ```bash
   # Start a new analysis
   curl -X POST http://localhost:8000/analyze \
     -H "Content-Type: application/json" \
     -d '{"repo_path": "/path/to/repo"}'
   ```

2. The API stores tasks in memory - they are cleared when the server restarts.

---

## Docker Issues

### Error: "Permission denied" when accessing files

**Problem:** The Docker container runs as a non-root user (`appuser`).

**Solutions:**
1. Run as root temporarily for testing:
   ```bash
   docker run --rm -u root git-mutation-scanner scan /app/data
   ```

2. Fix permissions on the host:
   ```bash
   chown -R 1000:1000 /path/to/your/repo
   ```

3. Or run Docker with current user's UID:
   ```bash
   docker run --rm -u "$(id -u):$(id -g)" git-mutation-scanner scan /app/repo
   ```

---

### Error: Container won't start

**Solutions:**
1. Check logs:
   ```bash
   docker logs git-mutation-api
   ```

2. Verify the image built correctly:
   ```bash
   docker build -f Dockerfile.api -t git-mutation-api .
   ```

3. Check for port conflicts:
   ```bash
   docker run -p 8000:8000 ...  # Ensure port 8000 is not in use
   ```

---

### Error: "healthcheck failed"

**Solutions:**
1. Test the health endpoint manually:
   ```bash
   docker exec -it git-mutation-api python -c \
     "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
   ```

2. Check if uvicorn is running:
   ```bash
   docker exec -it git-mutation-api ps aux
   ```

---

## Repository Analysis Issues

### Analysis takes too long

**Solutions:**
1. Limit the analysis depth:
   ```bash
   mutation-scanner scan /path/to/repo --depth 100
   ```

2. Use faster analysis modes:
   ```bash
   mutation-scanner scan /path/to/repo --mode stream
   ```

3. Use the streaming mode for large repositories:
   ```bash
   mutation-scanner scan /path/to/repo --stream
   ```

---

### No hotspots detected

**Possible Causes:**
1. Repository has low activity
2. Threshold is set too high
3. Repository is too small

**Solutions:**
1. Lower the threshold:
   ```bash
   mutation-scanner scan /path/to/repo --hotspot-threshold 1.0
   ```

2. Analyze more commits:
   ```bash
   mutation-scanner scan /path/to/repo --depth 500
   ```

3. Use `--full` for complete analysis:
   ```bash
   mutation-scanner scan /path/to/repo --full
   ```

---

### Memory exhausted on large repositories

**Solutions:**
1. Use streaming mode:
   ```bash
   mutation-scanner scan /path/to/repo --stream
   ```

2. Limit depth:
   ```bash
   mutation-scanner scan /path/to/repo --depth 100
   ```

3. Increase available memory:
   ```bash
   # For Docker
   docker run --memory=4g ...
   ```

---

## Performance Issues

### Slow Git operations

**Solutions:**
1. Enable Git LFS for large files:
   ```bash
   git lfs install
   git lfs track "*.zip"
   ```

2. Clean up repository:
   ```bash
   git gc --aggressive
   git prune
   ```

3. Use shallow clone for testing:
   ```bash
   git clone --depth 1 /path/to/repo
   ```

---

### High CPU usage

**Solutions:**
1. Reduce parallel workers:
   ```bash
   # In config.yaml, set:
   # analysis:
   #   max_workers: 2
   ```

2. Use streaming mode:
   ```bash
   mutation-scanner scan /path/to/repo --stream
   ```

3. Limit analysis scope:
   ```bash
   mutation-scanner scan /path/to/repo --depth 50
   ```

---

## Diagnostic Command

The `diagnose` command helps identify issues:

```bash
# Basic system check
mutation-scanner diagnose

# With repository check
mutation-scanner diagnose --repo /path/to/repo

# Full diagnostic with repository analysis
mutation-scanner diagnose --repo /path/to/repo --full

# JSON output for automation
mutation-scanner diagnose --output json
```

---

## Getting Help

If you continue to experience issues:

1. Run the diagnostic command and check the recommendations
2. Check the logs:
   ```bash
   # CLI
   mutation-scanner scan /path/to/repo --verbose

   # API
   uvicorn src.web.api:app --host 0.0.0.0 --port 8000 --log-level debug
   ```

3. Open an issue on GitHub with your diagnostic output
