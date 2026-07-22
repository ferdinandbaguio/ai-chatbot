# Quickstart: Your First Pipeline in 5 Minutes

This guide gets you from zero to a running deployment pipeline on FBB.

## Prerequisites

- An FBB account (free tier works)
- A GitHub, GitLab, or Bitbucket repository
- The FBB CLI installed: `npm install -g @fbb/cli` or `brew install fbb`

## Step 1: Authenticate

```bash
fbb login
```

This opens your browser. Approve the request and your CLI is authenticated.

## Step 2: Connect your repository

From the root of your project:

```bash
fbb init
```

FBB detects your project type (Node.js, Python, Docker, etc.) and generates a starter `fbb.yml` file.

## Step 3: Define your pipeline

Open the generated `fbb.yml`. A minimal pipeline looks like this:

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
git add fbb.yml
git commit -m "Add FBB pipeline"
git push
```

FBB picks up the push automatically. Watch the run live:

```bash
fbb logs --follow
```

Or open the FBB dashboard at [app.fbbci.io](https://app.fbbci.io).

## Step 5: Check the deployment

Once the pipeline finishes, your app is live. Get the deployment URL:

```bash
fbb status --env production
```

## Next steps

- Configure environment variables: see **Pipeline Configuration**
- Set up branch previews: see **Deployments**
- Invite your team: **Settings â†’ Team**

