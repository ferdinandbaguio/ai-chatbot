# Deployment Strategies

Orion supports three deployment strategies. Choose based on your risk tolerance and infrastructure.

## Rolling deployment

The default strategy. Orion replaces instances one at a time, so the old version keeps serving traffic until the new one is healthy.

```yaml
stages:
  - name: deploy
    strategy: rolling
    target: production
    rolling:
      max_unavailable: 1     # instances allowed down at once
      max_surge: 1           # extra instances allowed during rollout
      health_check:
        path: /health
        interval: 10s
        timeout: 5s
        healthy_threshold: 2
        unhealthy_threshold: 3
```

**When to use:** Most production services. Safe default. Requires at least 2 instances.

**Rollback:** `orion rollback --env production` — promotes the previous healthy build.

## Blue-green deployment

Orion spins up a full parallel environment (green), runs smoke tests, then cuts traffic over instantly. Blue stays warm for instant rollback.

```yaml
stages:
  - name: deploy
    strategy: blue-green
    target: production
    blue_green:
      smoke_test:
        run: npm run smoke
        timeout: 5
      cutover: automatic        # or "manual" to require dashboard approval
      keep_old_for: 30m         # how long to keep the old env warm
```

**When to use:** Zero-downtime releases where a rolling restart is too risky (e.g. database migrations, breaking API changes).

**Cost:** You pay for double capacity during the cutover window.

## Canary deployment

Routes a small percentage of traffic to the new version. Orion monitors error rates and latency; if metrics stay healthy, it gradually shifts more traffic until the rollout is complete.

```yaml
stages:
  - name: deploy
    strategy: canary
    target: production
    canary:
      initial_weight: 5         # % of traffic to new version
      step_weight: 20           # % to add on each promotion
      step_interval: 10m        # time between promotions
      auto_promote: true        # promote automatically if healthy
      metrics:
        error_rate_threshold: 1.0     # % — abort if exceeded
        p99_latency_threshold: 500    # ms — abort if exceeded
```

**When to use:** High-traffic services where you want real-user validation before full rollout.

**Requirements:** Metrics integration must be configured (Datadog, Prometheus, or Orion's built-in metrics).

## Health checks

All strategies support health checks. Orion will not promote an instance that fails its health check.

```yaml
health_check:
  path: /health          # HTTP GET endpoint
  port: 8080             # defaults to your app's primary port
  interval: 10s
  timeout: 5s
  healthy_threshold: 2   # consecutive successes to mark healthy
  unhealthy_threshold: 3 # consecutive failures to mark unhealthy
```

The health endpoint must return HTTP 200. Any other status code is treated as unhealthy.

## Environment promotion

Promote a build from staging to production without rebuilding:

```bash
orion promote --from staging --to production --build <build-id>
```

This re-uses the exact artifact from the staging build, guaranteeing what you tested is what you ship.

## Rollbacks

```bash
orion rollback --env production              # roll back to previous build
orion rollback --env production --build abc  # roll back to specific build
```

Rollbacks use the same deployment strategy as the original deploy. A rolling rollback is still rolling.
