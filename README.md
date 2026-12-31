# Salesforce CI/CD

A reusable, Python-based CI/CD workflow for Salesforce projects. All the Salesforce automation lives in this tool as plain commands; your CI/CD platform only runs those commands. The same process therefore works on GitHub Actions, GitLab CI, Jenkins, Azure DevOps, or any other runner.

## Why this project?

Your Salesforce source code lives in its own repository. This CI/CD tool is maintained **separately** and cloned into a `salesforce-cicd/` directory under the Salesforce project root during the job.

That separation is the core idea: the workflow is not tied to a single CI/CD product. Each platform handles only the generic parts — checkout, secrets, approvals, and job orchestration — while the Salesforce logic stays here, as commands you invoke.

## How it works

```mermaid
flowchart TB
    A(["📁 Clone Salesforce repo"])
    B(["📁 Clone CI/CD tool"])
    C["⚙️ Configure"]
    H["🧹 Hygiene (optional)"]
    D["🔑 Authenticate"]
    E["🛠️ Prepare"]
    U["📦 Build UIBundles"]
    F["✓ Validate"]
    G{"Validation passed?"}
    DP(["✅ Deploy"])
    I(["❌ Errors & logs"])

    A --> B --> C --> H --> D --> E --> U --> F --> G
    G -->|Yes| DP
    G -->|No| I

    classDef process fill:#ffffff,stroke:#64748b,color:#1e293b,stroke-width:1.5px
    classDef decision fill:#f1f5f9,stroke:#64748b,color:#1e293b,stroke-width:2px
    classDef success fill:#ecfdf5,stroke:#16a34a,color:#166534,stroke-width:2px
    classDef failure fill:#fef2f2,stroke:#dc2626,color:#991b1b,stroke-width:2px

    class A,B,C,H,D,E,U,F process
    class G decision
    class DP success
    class I failure
```

> `Hygiene` and `Build UIBundles` are optional: hygiene is an early gate you can enable, and the UIBundle build runs only when the project actually contains uiBundles.

## Quick start

Follow these steps once in your CI/CD pipeline. Each step is a command this tool provides (except checkout and installing prerequisites, which the platform does).

1. **Check out both repositories.** Clone your Salesforce project, then clone this tool into a `salesforce-cicd/` directory under the Salesforce project root.
2. **Install prerequisites.** Python 3 and the Salesforce CLI (`sf`). Add Node.js **only if your project has uiBundles** — see [Node.js — when and how](#nodejs--when-and-how).
3. **Provide configuration and secrets.** Supply `auth_url` as a secret and set `SF_TARGET_ENV` — see [Configuration](#configuration).
4. **Run the commands in order:**

   ```bash
   python salesforce-cicd/cicd.py hygiene       # optional early gate
   python salesforce-cicd/cicd.py authenticate
   python salesforce-cicd/cicd.py prepare
   python salesforce-cicd/cicd.py uibundle      # builds uiBundles (skips if none)
   python salesforce-cicd/cicd.py validate      # dry-run on pull requests
   python salesforce-cicd/cicd.py deploy        # on merge/push
   ```

   Typically `validate` runs on pull requests and `deploy` runs on merge. Everything before them is shared by both.

> **Cross-platform note:** examples use `python salesforce-cicd/cicd.py ...`. The commands are identical on every platform; on Windows PowerShell you may also write the path with backslashes (`python .\salesforce-cicd\cicd.py ...`).

## Prerequisites

- **Python 3**
- **Salesforce CLI (`sf`)** installed and available in `PATH`
- **Node.js** — only if the Salesforce project contains uiBundles (needed for `npm`). See [Node.js — when and how](#nodejs--when-and-how).
- A Salesforce project repository
- A CI/CD runner with access to both repositories
- Salesforce authentication credentials and the required org permissions

## Configuration

| Variable | Type | Description |
|---|---|---|
| `auth_url` | Secret | Salesforce authentication URL for the target org. |
| `SF_TARGET_ENV` | Environment variable | Target environment. Accepted values: `dev`, `test`, `prod`. |

### Authentication

`config/config.json` is a configuration file this workflow requires. Copy it from the `config/` directory of this tool into the Salesforce project's `config/` directory. It contains the `#{auth_url}#` placeholder the workflow expects.

The CI/CD platform provides `auth_url` as a **secret**. The workflow substitutes the value at runtime before authenticating. **Never** commit a real authentication URL or print it in logs.

### Environment-specific preparation

Set `SF_TARGET_ENV` to `dev`, `test`, or `prod`. The workflow uses the matching `before-deploy-{env}.json` configuration.

An example file, `config/before-deploy-dev.json`, is included — use it as a reference and adjust the rules to match your project. The Salesforce project should also contain any files referenced by the preparation rules, including the `filereplacement/` directory when file replacement is configured.

## Commands

Run the commands from the Salesforce project root, with this repository cloned under `salesforce-cicd/`.

### Core stages

#### Authenticate

```bash
python salesforce-cicd/cicd.py authenticate
```

Authenticates to Salesforce and records the target org for the stages that follow, so every stage targets the intended org explicitly rather than a shared CLI default.

#### Prepare

```bash
python salesforce-cicd/cicd.py prepare
```

Applies the preparation rules selected by `SF_TARGET_ENV` (file replacements and supported metadata updates). Run it before validation or deployment.

#### Validate

```bash
python salesforce-cicd/cicd.py validate
```

Runs a validation-only deployment (dry run) against the target org to surface metadata and test failures without deploying.

#### Deploy

```bash
python salesforce-cicd/cicd.py deploy
```

Deploys the prepared source to the authenticated target org. Run it only after successful validation and any approvals your organization requires.

### Additional stages

#### Repository hygiene (optional)

```bash
python salesforce-cicd/cicd.py hygiene
```

Reports files that are tracked in Git but should not be, such as dependency (`node_modules`) or build-output (`dist`) directories. The check is based on Git tracking (`git ls-files`), so a build output created during a CI run is **not** reported as long as it is not committed.

This command is report-only: it never deletes files and never modifies the repository, `.gitignore`, or `.forceignore`. It exits with code `7` when forbidden tracked files are found and `0` when the repository is clean, so a platform can run it as an early gate and stop the pipeline on a non-zero exit.

#### Build UIBundles

```bash
python salesforce-cicd/cicd.py uibundle
```

Detects UIBundle applications under `force-app` and builds each one with `npm ci` followed by `npm run build`, then verifies the build output directory (`dist` by default). If the project has **no** uiBundles, the stage skips cleanly — no Node or npm work happens.

Requires Node.js when uiBundles exist — see [Node.js — when and how](#nodejs--when-and-how).

**Optional build cache** — reuse a previous build when an application's source has not changed:

```bash
python salesforce-cicd/cicd.py uibundle                     # no cache — always builds
python salesforce-cicd/cicd.py uibundle --build-cache       # cache on, path computed by the tool
python salesforce-cicd/cicd.py uibundle --build-cache <path>  # cache on, at <path>
```

See [Build cache — how to use it](#build-cache--how-to-use-it).

## Node.js — when and how

Node.js is needed **only** for the `uibundle` stage, and only when the project actually contains uiBundles (the stage runs `npm`). The tool does **not** install Node itself — providing it is the platform's job, exactly like Python and the Salesforce CLI.

- **GitHub Actions (`ubuntu-latest`):** Node.js is already preinstalled, so usually nothing to add.
- **Other platforms / runners without Node, or when you need a specific version:** add a Node.js install step **before** the `uibundle` command.

Example (GitHub Actions), placed before the Build UIBundles step:

```yaml
- name: Set up Node.js
  uses: actions/setup-node@v6
  with:
    node-version: '22'

- name: Build UIBundles
  run: python salesforce-cicd/cicd.py uibundle
```

## Build cache — how to use it

The `--build-cache` flag makes the tool reuse a previously built `dist` when an application's source is unchanged, skipping `npm ci` and `npm run build`. The build still happens the first time, and whenever the source changes; unchanged applications are reused.

**How the responsibility splits** (this keeps it generic across platforms):

- **The tool** owns all the logic: it fingerprints each application's source, decides reuse vs. rebuild, and reads/writes the cached output. Nothing here is platform-specific.
- **The platform** only needs to **persist the cache directory across runs** — a single, generic cache step. Without it, the tool simply builds every time (no breakage, just no speedup).

The cache directory defaults to `salesforce-cicd/.runtime/cache` (override with `--build-cache <path>`). Point your platform's cache mechanism at that directory:

- **GitHub Actions** — `actions/cache` on the directory, before the Build UIBundles step:

  ```yaml
  - name: Persist UIBundle build cache
    uses: actions/cache@v6
    with:
      path: salesforce-cicd/.runtime/cache
      key: uibundle-cache-${{ runner.os }}-${{ github.ref_name }}-${{ github.run_id }}
      restore-keys: |
        uibundle-cache-${{ runner.os }}-${{ github.ref_name }}-
        uibundle-cache-${{ runner.os }}-

  - name: Build UIBundles
    run: python salesforce-cicd/cicd.py uibundle --build-cache
  ```

- **GitLab CI** — `cache:` with `paths: [salesforce-cicd/.runtime/cache]`.
- **Jenkins** — a workspace-cache plugin (for example *Job Cacher*) pointed at the same directory.

The build cache is a best-effort accelerator: if the cache is missing or cannot be read, the tool logs a warning and builds from scratch — it never fails the pipeline.

## CI/CD platform responsibilities

The platform checks out both repositories, installs prerequisites (including Node.js when the project has uiBundles), persists the build-cache directory when `--build-cache` is used, securely provides environment variables, invokes the commands in order, enforces approvals (especially for production), and reacts to exit codes.

The Python workflow contains the reusable Salesforce operations. Integrating it with another CI/CD platform should not require rewriting the core workflow — only the generic platform wiring differs.

## Project documentation

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for a file-by-file explanation of the Python modules and the Salesforce project configuration files.

## Security notes

- Store authentication credentials in the CI/CD platform's secret store.
- Never commit real authentication URLs or credentials.
- Restrict Salesforce permissions and protect production deployments with pipeline approvals.
- Handle logs, workspaces, and build artifacts according to your organization's security policies.
