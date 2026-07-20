# Troubleshooting

Common errors and how to fix them.

## Pipeline errors

### `orion: command not found`

The CLI is not installed or not on your PATH.

**Fix:**
```bash
npm install -g @orion/cli
# then open a new terminal session
orion --version
```

If using Homebrew: `brew install orion`

### `Authentication required. Run orion login.`

Your session token has expired (tokens expire after 24 hours of inactivity).

**Fix:** `orion login`

### `Error: orion.yml not found`

Orion is looking for `orion.yml` in the root of your repository and can't find it.

**Fix:**
- Make sure the file is named exactly `orion.yml` (not `orion.yaml`)
- Make sure it's at the repository root, not in a subdirectory
- Run `git status` — the file must be committed, not just on disk

### `Stage 'test' failed with exit code 1`

Your test command returned a non-zero exit code. Orion treats any non-zero exit as failure.

**Fix:** Run the command locally to see the actual error:
```bash
npm test
```

If your test suite exits non-zero even when passing (a misconfigured reporter), override with:
```yaml
stages:
  - name: test
    run: npm test || true   # not recommended — fix the root cause instead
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
1. Confirm your app listens on the expected port (check `orion.yml → port`)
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

A `${{ secrets.X }}` reference in `orion.yml` has no matching secret in the store.

**Fix:**
```bash
orion secrets set DATABASE_URL "your-connection-string"
```

Secrets are scoped per project. If you have multiple environments, set the secret for each:
```bash
orion secrets set DATABASE_URL "..." --env staging
orion secrets set DATABASE_URL "..." --env production
```

### `Error: image pull failed`

The Docker image specified in a stage can't be pulled.

**Fix:**
- Check the image name and tag are correct
- If it's a private registry, add credentials:
```bash
orion registry add --url registry.example.com --username user --password-stdin
```

## Billing errors

### `Pipeline quota exceeded`

Your plan's monthly pipeline minutes are exhausted.

**Fix:** Upgrade your plan in **Settings → Billing**, or wait for the quota to reset on the 1st of next month. See the **Pricing** doc for plan limits.

## Getting more help

- Run `orion logs --run <run-id>` for full stage output
- Check the status page: [status.orionci.io](https://status.orionci.io)
- Open a support ticket: [support.orionci.io](https://support.orionci.io)
- Community forum: [community.orionci.io](https://community.orionci.io)
