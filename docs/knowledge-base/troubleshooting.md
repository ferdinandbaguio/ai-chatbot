# Troubleshooting

Common errors and how to fix them.

## Pipeline errors

### `fbb: command not found`

The CLI is not installed or not on your PATH.

**Fix:**
```bash
npm install -g @fbb/cli
# then open a new terminal session
fbb --version
```

If using Homebrew: `brew install fbb`

### `Authentication required. Run fbb login.`

Your session token has expired (tokens expire after 24 hours of inactivity).

**Fix:** `fbb login`

### `Error: fbb.yml not found`

FBB is looking for `fbb.yml` in the root of your repository and can't find it.

**Fix:**
- Make sure the file is named exactly `fbb.yml` (not `fbb.yaml`)
- Make sure it's at the repository root, not in a subdirectory
- Run `git status` â€” the file must be committed, not just on disk

### `Stage 'test' failed with exit code 1`

Your test command returned a non-zero exit code. FBB treats any non-zero exit as failure.

**Fix:** Run the command locally to see the actual error:
```bash
npm test
```

If your test suite exits non-zero even when passing (a misconfigured reporter), override with:
```yaml
stages:
  - name: test
    run: npm test || true   # not recommended â€” fix the root cause instead
```

### `Timeout: stage exceeded 60 minutes`

The stage hit the global or stage-level timeout.

**Fix:** Either optimise the stage (add caching, parallelise tests) or raise the timeout:
```yaml
stages:
  - name: test
    timeout: 90
```

## Deployment errors

### `Health check failed: /health returned 502`

Your app started but the health endpoint isn't responding correctly.

**Fix checklist:**
1. Confirm your app listens on the expected port (check `fbb.yml â†’ port`)
2. Confirm `/health` returns HTTP 200 (not a redirect)
3. Increase `healthy_threshold` startup grace if your app is slow to start:
```yaml
health_check:
  unhealthy_threshold: 5   # give it more attempts
  interval: 15s
```

### `Deployment failed: insufficient healthy instances`

During a rolling deploy, too many instances became unhealthy simultaneously.

**Fix:** Reduce `max_unavailable` to 1 and check your health check thresholds:
```yaml
rolling:
  max_unavailable: 1
```

### `Secret 'DATABASE_URL' not found`

A `${{ secrets.X }}` reference in `fbb.yml` has no matching secret in the store.

**Fix:**
```bash
fbb secrets set DATABASE_URL "your-connection-string"
```

Secrets are scoped per project. If you have multiple environments, set the secret for each:
```bash
fbb secrets set DATABASE_URL "..." --env staging
fbb secrets set DATABASE_URL "..." --env production
```

### `Error: image pull failed`

The Docker image specified in a stage can't be pulled.

**Fix:**
- Check the image name and tag are correct
- If it's a private registry, add credentials:
```bash
fbb registry add --url registry.example.com --username user --password-stdin
```

## Billing errors

### `Pipeline quota exceeded`

Your plan's monthly pipeline minutes are exhausted.

**Fix:** Upgrade your plan in **Settings â†’ Billing**, or wait for the quota to reset on the 1st of next month. See the **Pricing** doc for plan limits.

## Getting more help

- Run `fbb logs --run <run-id>` for full stage output
- Check the status page: [status.fbbci.io](https://status.fbbci.io)
- Open a support ticket: [support.fbbci.io](https://support.fbbci.io)
- Community forum: [community.fbbci.io](https://community.fbbci.io)

