# Web API Documentation - Git Mutation Scanner

This document describes the REST API endpoints provided by Git Mutation Scanner.

## Base URL

```
http://localhost:8000
```

## Authentication

None required by default. In production, consider adding API key authentication.

## Endpoints

### 1. Health Check

Get the current health status of the API service.

**Endpoint:** `GET /healthz`

**Description:** Returns service status, version, uptime, and internal component health checks.

#### Request Example

```bash
curl http://localhost:8000/healthz
```

#### Response

**200 OK**

```json
{
  "status": "ok",
  "version": "0.1.0",
  "uptime_seconds": 123.45,
  "checks": {
    "cache": "healthy",
    "storage": "healthy"
  }
}
```

---

### 2. API Information

Get information about the API.

**Endpoint:** `GET /info`

**Description:** Returns API name, version, description, and list of available endpoints.

#### Request Example

```bash
curl http://localhost:8000/info
```

#### Response

**200 OK**

```json
{
  "name": "Git Mutation Scanner API",
  "version": "0.1.0",
  "description": "Analyze code changes using biological mutation models.",
  "endpoints": {
    "GET /healthz": "Health check",
    "GET /info": "API information",
    "POST /analyze": "Analyze a repository",
    "GET /status/{task_id}": "Get task status",
    "GET /results/{task_id}": "Get full analysis results",
    "GET /hotspots/{task_id}": "Get hotspots only"
  }
}
```

---

### 3. Analyze Repository

Analyze a Git repository for mutation patterns and hotspots.

**Endpoint:** `POST /analyze`

**Description:** Starts an analysis task for the specified repository. Returns immediately with a task ID (asynchronous) or complete results (synchronous).

#### Request Body

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `repo_path` | string | Yes | Path to the Git repository |
| `depth` | integer | No | Maximum number of commits to analyze (default: all) |
| `min_churn_threshold` | float | No | Minimum churn score for hotspots (0-10, default: none) |
| `include_hotspots` | boolean | No | Include hotspot detection (default: true) |
| `include_entropy` | boolean | No | Include entropy calculations (default: true) |
| `include_mutation` | boolean | No | Include mutation spectrum analysis (default: true) |

#### Query Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `sync` | boolean | If true, run analysis synchronously |

#### Request Examples

##### Asynchronous analysis (default)

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "repo_path": "/path/to/repo",
    "include_hotspots": true,
    "include_mutation": true
  }'
```

##### Synchronous analysis

```bash
curl -X POST "http://localhost:8000/analyze?sync=true" \
  -H "Content-Type: application/json" \
  -d '{
    "repo_path": "/path/to/repo"
  }'
```

##### With custom thresholds

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "repo_path": "/path/to/repo",
    "min_churn_threshold": 5.0,
    "depth": 100
  }'
```

#### Response

**200 OK**

```json
{
  "task_id": "uuid-here",
  "status": "pending",
  "repository_path": "/path/to/repo",
  "summary": null,
  "hotspots": [],
  "mutation_spectrum": null,
  "authors": {}
}
```

#### Error Responses

| Status | Code | Description |
|--------|------|-------------|
| 400 | `invalid_path` | Repository path does not exist |
| 400 | `not_directory` | Path is not a directory |
| 500 | `analysis_failed` | Analysis failed due to internal error |

---

### 4. Get Task Status

Check the status of an analysis task.

**Endpoint:** `GET /status/{task_id}`

**Description:** Returns the current status and progress of an analysis task.

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `task_id` | string | Task ID returned from `/analyze` |

#### Query Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `verbose` | boolean | Include detailed progress information |

#### Request Examples

##### Basic status

```bash
curl http://localhost:8000/status/4f8a7b9e-1234-5678-90ab-cdef01234567
```

##### Detailed status

```bash
curl "http://localhost:8000/status/4f8a7b9e-1234-5678-90ab-cdef01234567?verbose=true"
```

#### Response

**200 OK**

```json
{
  "task_id": "4f8a7b9e-1234-5678-90ab-cdef01234567",
  "status": "processing",
  "repository_path": "/path/to/repo",
  "progress": 75.0,
  "error": null,
  "result_available": false
}
```

**Status Values:**
- `pending`: Task is queued
- `processing`: Analysis is in progress
- `completed`: Analysis finished successfully
- `failed`: Analysis encountered an error

#### Error Responses

| Status | Code | Description |
|--------|------|-------------|
| 404 | `task_not_found` | Task ID not found |

---

### 5. Get Analysis Results

Retrieve the full analysis results for a completed task.

**Endpoint:** `GET /results/{task_id}`

**Description:** Returns complete analysis results including summary, hotspots, mutation spectrum, and author statistics.

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `task_id` | string | Task ID returned from `/analyze` |

#### Query Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `include_hotspots` | boolean | Include hotspot details (default: true) |
| `include_mutations` | boolean | Include mutation spectrum data (default: true) |

#### Request Examples

##### Get all results

```bash
curl http://localhost:8000/results/4f8a7b9e-1234-5678-90ab-cdef01234567
```

##### Get results without hotspots

```bash
curl "http://localhost:8000/results/4f8a7b9e-1234-5678-90ab-cdef01234567?include_hotspots=false"
```

##### Get results without mutations

```bash
curl "http://localhost:8000/results/4f8a7b9e-1234-5678-90ab-cdef01234567?include_mutations=false"
```

#### Response

**200 OK**

```json
{
  "task_id": "4f8a7b9e-1234-5678-90ab-cdef01234567",
  "status": "completed",
  "repository_path": "/path/to/repo",
  "summary": {
    "total_commits": 150,
    "total_files": 25,
    "total_additions": 5200,
    "total_deletions": 1800,
    "hotspots_count": 3,
    "date_range": {
      "start": "2025-01-01T00:00:00",
      "end": "2025-03-15T00:00:00"
    }
  },
  "hotspots": [
    {
      "file_path": "src/core/processor.py",
      "churn_score": 8.5,
      "mutation_signatures": {
        "insertion": 0.3,
        "deletion": 0.2,
        "substitution": 0.5
      },
      "risk_level": "critical",
      "author_entropy": 2.1,
      "time_entropy": 1.8,
      "recent_commits": 15,
      "total_commits": 45,
      "first_commit": "2025-01-01T00:00:00",
      "last_commit": "2025-03-15T00:00:00"
    }
  ],
  "mutation_spectrum": {
    "total_mutations": 150,
    "mutation_type_distribution": {
      "insertion": 45,
      "deletion": 30,
      "substitution": 75
    },
    "average_mutation_rate": 1.0
  },
  "authors": {
    "alice": 80,
    "bob": 50,
    "charlie": 20
  }
}
```

#### Error Responses

| Status | Code | Description |
|--------|------|-------------|
| 404 | `task_not_found` | Task ID not found |
| 500 | `analysis_failed` | Analysis failed |
| 400 | `task_not_completed` | Task not completed yet |

---

### 6. Get Hotspots Only

Retrieve only hotspot information for a completed task.

**Endpoint:** `GET /hotspots/{task_id}`

**Description:** Returns filtered results containing only hotspots and summary information.

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `task_id` | string | Task ID returned from `/analyze` |

#### Request Examples

##### Get hotspots

```bash
curl http://localhost:8000/hotspots/4f8a7b9e-1234-5678-90ab-cdef01234567
```

##### Filter high-risk hotspots with jq

```bash
curl http://localhost:8000/hotspots/4f8a7b9e-1234-5678-90ab-cdef01234567 | \
  jq '.hotspots[] | select(.risk_level == "critical" or .risk_level == "high")'
```

#### Response

**200 OK**

```json
{
  "task_id": "4f8a7b9e-1234-5678-90ab-cdef01234567",
  "status": "completed",
  "repository_path": "/path/to/repo",
  "hotspots": [
    {
      "file_path": "src/core/processor.py",
      "churn_score": 8.5,
      "mutation_signatures": {
        "insertion": 0.3,
        "deletion": 0.2,
        "substitution": 0.5
      },
      "risk_level": "critical",
      "author_entropy": 2.1,
      "time_entropy": 1.8,
      "recent_commits": 15,
      "total_commits": 45
    },
    {
      "file_path": "src/mutation_analyzer.py",
      "churn_score": 6.2,
      "mutation_signatures": {
        "insertion": 0.4,
        "deletion": 0.1,
        "substitution": 0.5
      },
      "risk_level": "high",
      "author_entropy": 1.5,
      "time_entropy": 1.2,
      "recent_commits": 8,
      "total_commits": 25
    }
  ],
  "summary": {
    "total_commits": 150,
    "total_files": 25,
    "total_additions": 5200,
    "total_deletions": 1800,
    "hotspots_count": 3,
    "date_range": {
      "start": "2025-01-01T00:00:00",
      "end": "2025-03-15T00:00:00"
    }
  }
}
```

#### Error Responses

| Status | Code | Description |
|--------|------|-------------|
| 404 | `task_not_found` | Task ID not found |
| 500 | `analysis_failed` | Analysis failed |
| 400 | `task_not_completed` | Task not completed yet |

---

### 7. Batch Analyze

Analyze multiple repositories concurrently.

**Endpoint:** `POST /batch-analyze`

**Description:** Starts batch analysis tasks for multiple repositories and returns task IDs for each.

#### Request Body

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `repo_paths` | array | Yes | List of repository paths to analyze |
| `depth` | integer | No | Maximum commits per repository |
| `max_workers` | integer | No | Maximum concurrent workers (default: 4, max: 16) |

#### Request Example

```bash
curl -X POST http://localhost:8000/batch-analyze \
  -H "Content-Type: application/json" \
  -d '{
    "repo_paths": [
      "/path/to/repo1",
      "/path/to/repo2",
      "/path/to/repo3"
    ],
    "depth": 50,
    "max_workers": 2
  }'
```

#### Response

**200 OK**

```json
{
  "/path/to/repo1": "task-id-1-uuid",
  "/path/to/repo2": "task-id-2-uuid",
  "/path/to/repo3": "task-id-3-uuid"
}
```

#### Checking Batch Task Status

```bash
# Check status of all tasks
curl http://localhost:8000/status/task-id-1-uuid
curl http://localhost:8000/status/task-id-2-uuid
curl http://localhost:8000/status/task-id-3-uuid

# Get all results
curl http://localhost:8000/results/task-id-1-uuid
curl http://localhost:8000/results/task-id-2-uuid
curl http://localhost:8000/results/task-id-3-uuid
```

#### Error Responses

| Status | Code | Description |
|--------|------|-------------|
| 400 | `invalid_request` | Invalid request body or empty repository list |
| 500 | `internal_error` | Internal error during task creation |

---

## Hotspot Fields

Each hotspot in the response includes the following fields:

| Field | Type | Description |
|-------|------|-------------|
| `file_path` | string | Path to the file relative to repository root |
| `churn_score` | float | Combined score (0-10) based on change frequency, entropy, and recent activity |
| `mutation_signatures` | object | Distribution of mutation types (insertion, deletion, substitution) |
| `risk_level` | string | Assessment category: `low`, `medium`, `high`, `critical` |
| `author_entropy` | float | Entropy of contributor distribution (higher = more contributors) |
| `time_entropy` | float | Entropy of timestamp distribution (higher = more evenly distributed) |
| `recent_commits` | integer | Number of commits in recent analysis window |
| `total_commits` | integer | Total commit count for the file |
| `first_commit` | string | ISO 8601 date of first commit |
| `last_commit` | string | ISO 8601 date of last commit |

---

## Error Codes

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `invalid_path` | 400 | Repository path does not exist |
| `not_directory` | 400 | Path is not a directory |
| `task_not_found` | 404 | Task ID not found |
| `task_not_completed` | 400 | Task not completed yet |
| `analysis_failed` | 500 | Analysis failed due to internal error |
| `invalid_request` | 400 | Invalid request body |
| `internal_error` | 500 | Internal server error |

---

## Rate Limiting

No rate limiting by default. Configure uvicorn or use a reverse proxy (nginx, Traefik) for production rate limiting.

## CORS

CORS is enabled for all origins by default. Configure the CORS middleware in `src/web/api.py` for production use.

---

## API Documentation (Swagger UI)

The API includes auto-generated documentation:

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

Both interactive documentation pages can be used to explore and test endpoints directly in the browser.

---

## Example Workflow

Here's a complete example of analyzing a repository:

```bash
# 1. Start the API server
uvicorn src.web.api:app --host 0.0.0.0 --port 8000

# 2. Check health
curl http://localhost:8000/healthz

# 3. Start analysis
TASK_ID=$(curl -s -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"repo_path": "/path/to/repo"}' | jq -r '.task_id')

# 4. Check progress
curl "http://localhost:8000/status/$TASK_ID?verbose=true"

# 5. Get results
curl "http://localhost:8000/results/$TASK_ID" | jq .

# 6. Get hotspots only
curl "http://localhost:8000/hotspots/$TASK_ID" | jq '.hotspots'
```

---

## Troubleshooting

### Connection Refused

Ensure the API server is running:
```bash
uvicorn src.web.api:app --host 0.0.0.0 --port 8000
```

### Repository Not Found

Verify the repository path exists and is accessible by the server process.

### Task Timeout

For large repositories, use the `depth` parameter to limit analysis scope or increase server timeout settings.

### Memory Issues

Use `depth` to limit commits and run analysis in smaller batches.
