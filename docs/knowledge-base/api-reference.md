# API Reference

Base URL: `https://api.orionci.io/v1`

All requests require authentication via Bearer token. Generate tokens in **Settings → API Tokens**.

```
Authorization: Bearer <your-token>
```

Rate limits: 1,000 requests/hour on Starter, 5,000/hour on Growth, unlimited on Enterprise.

---

## Pipelines

### List pipelines

```
GET /pipelines
```

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `repo` | string | Filter by repository slug (e.g. `acme/my-app`) |
| `page` | integer | Page number (default: 1) |
| `per_page` | integer | Results per page (default: 20, max: 100) |

**Response:**
```json
{
  "pipelines": [
    {
      "id": "pip_01j2k3",
      "name": "my-app",
      "repo": "acme/my-app",
      "created_at": "2024-01-15T10:00:00Z"
    }
  ],
  "total": 1,
  "page": 1
}
```

### Get a pipeline

```
GET /pipelines/{pipeline_id}
```

### Trigger a pipeline run

```
POST /pipelines/{pipeline_id}/runs
```

**Body:**
```json
{
  "branch": "main",
  "env": {
    "EXTRA_VAR": "value"
  }
}
```

**Response:** `202 Accepted` with the new run object.

---

## Runs

### Get a run

```
GET /runs/{run_id}
```

**Response:**
```json
{
  "id": "run_abc123",
  "pipeline_id": "pip_01j2k3",
  "status": "running",
  "branch": "main",
  "commit": "a1b2c3d",
  "started_at": "2024-01-15T10:05:00Z",
  "finished_at": null,
  "stages": [
    {
      "name": "test",
      "status": "success",
      "duration_seconds": 42
    },
    {
      "name": "deploy",
      "status": "running",
      "duration_seconds": null
    }
  ]
}
```

**Status values:** `queued`, `running`, `success`, `failure`, `cancelled`, `skipped`

### Cancel a run

```
POST /runs/{run_id}/cancel
```

### Get run logs

```
GET /runs/{run_id}/logs
```

Streams newline-delimited log lines. Add `?stage=deploy` to filter by stage.

---

## Deployments

### List deployments

```
GET /deployments
```

Filter by `?env=production` to see only production deployments.

### Rollback

```
POST /deployments/rollback
```

**Body:**
```json
{
  "environment": "production",
  "build_id": "build_xyz"   // optional — omit to roll back to previous
}
```

---

## Webhooks

Orion can POST events to your endpoint. Configure in **Settings → Webhooks**.

**Event types:**

| Event | Fired when |
|-------|-----------|
| `run.started` | A pipeline run begins |
| `run.succeeded` | A run completes successfully |
| `run.failed` | A run fails |
| `deployment.succeeded` | A deployment completes |
| `deployment.failed` | A deployment fails |
| `deployment.rolled_back` | A rollback completes |

**Payload example (`run.failed`):**
```json
{
  "event": "run.failed",
  "run_id": "run_abc123",
  "pipeline": "my-app",
  "branch": "main",
  "failed_stage": "test",
  "timestamp": "2024-01-15T10:07:33Z"
}
```

Webhook requests include an `X-Orion-Signature` header (HMAC-SHA256) for verification.

---

## Errors

All errors follow this shape:

```json
{
  "error": {
    "code": "pipeline_not_found",
    "message": "No pipeline with ID pip_xyz exists.",
    "docs": "https://docs.orionci.io/errors/pipeline_not_found"
  }
}
```

| HTTP status | Meaning |
|-------------|---------|
| 400 | Invalid request body |
| 401 | Missing or invalid token |
| 403 | Token lacks permission for this action |
| 404 | Resource not found |
| 409 | Conflict (e.g. pipeline already running) |
| 429 | Rate limit exceeded |
| 500 | Internal server error |
