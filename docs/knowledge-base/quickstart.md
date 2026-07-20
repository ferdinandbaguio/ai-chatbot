# Quickstart: Your First Pipeline in 5 Minutes

This guide gets you from zero to a running deployment pipeline on Orion.

## Prerequisites

- An Orion account (free tier works)
- A GitHub, GitLab, or Bitbucket repository
- The Orion CLI installed: `npm install -g @orion/cli` or `brew install orion`

## Step 1: Authenticate

```bash
orion login
```

This opens your browser. Approve the request and your CLI is authenticated.

## Step 2: Connect your repository

From the root of your project:

```bash
orion init
```

Orion detects your project type (Node.js, Python, Docker, etc.) and generates a starter `orion.yml` file.

## Step 3: Define your pipeline

Open the generated `orion.yml`. A minimal pipeline looks like this:

```yaml
name: my-app
on:
  push:
    branches: [main]

stages:
  - name: build
    run: npm run build

  - name: test
    run: npm test

  - name: deploy
    strategy: rolling
    target: production
```

## Step 4: Push and watch

```bash
git add orion.yml
git commit -m "Add Orion pipeline"
git push
```

Orion picks up the push automatically. Watch the run live:

```bash
orion logs --follow
```

Or open the Orion dashboard at [app.orionci.io](https://app.orionci.io).

## Step 5: Check the deployment

Once the pipeline finishes, your app is live. Get the deployment URL:

```bash
orion status --env production
```

## Next steps

- Configure environment variables: see **Pipeline Configuration**
- Set up branch previews: see **Deployments**
- Invite your team: **Settings → Team**
