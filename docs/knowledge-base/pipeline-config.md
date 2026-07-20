# Pipeline Configuration Reference

The `orion.yml` file at the root of your repository defines your pipeline. This reference covers every field.

## Top-level keys

| Key | Required | Description |
|-----|----------|-------------|
| `name` | Yes | Pipeline name, shown in the dashboard |
| `on` | Yes | Trigger configuration |
| `stages` | Yes | Ordered list of pipeline stages |
| `env` | No | Global environment variables |
| `timeout` | No | Global timeout in minutes (default: 60) |
| `notifications` | No | Slack, email, or webhook alerts |

## Triggers (`on`)

```yaml
on:
  push:
    branches: [main, "release/*"]
  pull_request:
    branches: [main]
  schedule:
    - cron: "0 2 * * *"   # daily at 2am UTC
  manual: true             # allow dashboard/CLI trigger
```

## Stages

Each stage runs sequentially by default. Use `depends_on` for parallel execution.

```yaml
stages:
  - name: lint
    run: npm run lint

  - name: test
    run: npm test
    timeout: 10
    env:
      NODE_ENV: test

  - name: build
    run: npm run build
    depends_on: [lint, test]   # runs after both complete
    artifacts:
      - dist/

  - name: deploy
    depends_on: [build]
    strategy: rolling
    target: production
```

### Stage fields

| Field | Description |
|-------|-------------|
| `name` | Unique stage identifier |
| `run` | Shell command to execute |
| `image` | Docker image to run the command in (default: your project's detected image) |
| `env` | Stage-level environment variables (merge with global) |
| `timeout` | Stage timeout in minutes |
| `depends_on` | List of stage names that must succeed before this stage starts |
| `artifacts` | Paths to persist between stages |
| `strategy` | Deployment strategy: `rolling`, `blue-green`, or `canary` |
| `target` | Deployment target environment name |

## Environment variables

Define variables at global or stage level. Secret values must be stored in Orion's secret store — never hardcoded.

```yaml
env:
  APP_NAME: my-app
  LOG_LEVEL: info
  DATABASE_URL: ${{ secrets.DATABASE_URL }}   # reference a secret
```

Manage secrets:

```bash
orion secrets set DATABASE_URL "postgres://..."
orion secrets list
orion secrets delete DATABASE_URL
```

## Notifications

```yaml
notifications:
  slack:
    webhook: ${{ secrets.SLACK_WEBHOOK }}
    on: [failure, recovery]
  email:
    to: [ops@example.com]
    on: [failure]
```

Supported `on` values: `success`, `failure`, `recovery` (failure → success), `always`.

## Matrix builds

Run a stage across multiple configurations:

```yaml
stages:
  - name: test
    matrix:
      node: [18, 20, 22]
    run: npm test
    image: node:${{ matrix.node }}
```

## Caching

```yaml
stages:
  - name: install
    run: npm ci
    cache:
      key: npm-${{ hash("package-lock.json") }}
      paths: [node_modules/]
```

Cache keys support `${{ hash(...) }}` for file-based invalidation.
