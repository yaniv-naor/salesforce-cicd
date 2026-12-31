# Salesforce CI/CD — Code & Configuration Guide

This document explains the purpose of the main Python modules and the Salesforce project configuration files used by the workflow.

## 1. Main orchestration and configuration

| File | Purpose |
|---|---|
| `cicd.py` | Main orchestrator. Accepts the stage requested by the CI/CD pipeline, invokes the appropriate workflow, and returns an exit code. |
| `configuration/environment.py` | Reads and validates environment variables, including the selected target environment. |
| `configuration/config_manager.py` | Updates the Salesforce project configuration at runtime so the authentication placeholder can be replaced with the secret supplied by the CI/CD platform. |

## 2. Authentication and deployment

| File | Purpose |
|---|---|
| `authentication/authenticate.py` | Runs Salesforce CLI authentication and records the authenticated target org details for subsequent stages. |
| `deployment/deployment.py` | Implements Salesforce validation and deployment. Validation runs as a dry run; deployment performs the actual deployment to the selected org. |

## 3. Preparation steps

| File | Purpose |
|---|---|
| `preparation/prepare.py` | Loads the preparation configuration selected for the environment and coordinates the configured preparation operations. |
| `preparation/file_replacement.py` | Copies or replaces project files according to the configured source and target paths. |
| `preparation/workflows.py` | Applies configured changes to Salesforce Workflow metadata, including supported email alert settings. |
| `preparation/quick_actions.py` | Applies configured changes to Salesforce Quick Action metadata, including supported Send Email settings. |
| `preparation/duplication_rules.py` | Applies configured changes to the sort order of Salesforce Duplicate Rules. |

## 4. Repository hygiene

| File | Purpose |
|---|---|
| `hygiene/hygiene.py` | Standalone, report-only check that lists files tracked in Git that should not be, such as `node_modules` or `dist`. Based on `git ls-files`; never modifies the repository. Exits non-zero when violations are found. |

## 5. UIBundle build

| File | Purpose |
|---|---|
| `uibundle/runner.py` | Orchestrates the UIBundle stage: detection, manifest writing, and the per-application build. Skips cleanly when no applications are found, and enables the optional build cache when requested. |
| `uibundle/detect.py` | Scans `force-app` for `uiBundles` directories and lists the applications found, pruning directories that are never relevant (`node_modules`, `dist`, `.git`, `.sf`, `.sfdx`). |
| `uibundle/manifest.py` | Writes the detection result as a JSON manifest under the runtime directory. |
| `uibundle/build.py` | Builds each application with `npm ci` followed by `npm run build`, then verifies the build output directory. Stays unaware of caching; the per-application builder can be injected. |
| `uibundle/cache.py` | Optional build cache. Computes a source fingerprint, reuses a previously built output directory when the source is unchanged (skipping npm), and stores new builds, keeping only the latest per application. Any cache failure degrades gracefully to a full build. |

## 6. Shared utilities

| File | Purpose |
|---|---|
| `utils/command_runner.py` | Runs external commands such as the Salesforce CLI and npm (with an optional working directory), streams command output, and returns the execution result. |
| `utils/logger.py` | Centralizes logging for troubleshooting and execution records. |
| `utils/error_parser.py` | Parses Salesforce CLI output to extract deployment errors, test failures, and diagnostic information. |
| `utils/exit_codes.py` | Defines exit-code conventions used to communicate success and failure to the CI/CD platform. |
| `utils/path_security.py` | Provides shared path-validation helpers intended to prevent file operations from escaping their allowed base directories. |
| `utils/runtime_paths.py` | Resolves the shared runtime directory (`salesforce-cicd/.runtime/`) and the paths of runtime artifacts such as the log file, the authenticated target org file, the UIBundle manifest, and the build-cache directory. |

## 7. Salesforce project configuration and supporting files

These files belong to, or are used alongside, the Salesforce project. Their exact location should match the repository layout used by the CI/CD job.

| File or directory | Purpose |
|---|---|
| Salesforce project: `config/config.json` | Custom configuration file required by this CI/CD workflow. It already contains the `#{auth_url}#` placeholder expected by the tool; the workflow substitutes the secret at runtime. |
| `config/before-deploy-dev.json` | Example environment-specific preparation configuration included with the tool. Use it as a reference when creating or adapting files for other environments. |
| `config/before-deploy-{env}.json` | Environment-specific preparation rules selected by `SF_TARGET_ENV`, determining which preparation actions run before validation or deployment. |
| `filereplacement/` | Holds replacement files referenced by file-replacement rules. Contents depend on the project and its configuration. |
| `salesforce-cicd/.runtime/target_org.txt` | Stores the authenticated Salesforce username used by subsequent stages to target the intended org explicitly. Written during authentication under the shared runtime directory. |
| `salesforce-cicd/.runtime/cicd.log` | Workflow log file used for troubleshooting. Logs must not contain authentication URLs, credentials, or other sensitive values. |
| `salesforce-cicd/.runtime/uibundle-manifest.json` | UIBundle detection result (the applications found), regenerated on each run. Not a source of truth and not committed. |
| `salesforce-cicd/.runtime/cache/` | Optional UIBundle build cache used by `uibundle --build-cache`. The CI/CD platform persists this directory across runs; the tool reuses stored output when an application's source is unchanged. |

## 8. Typical execution flow

1. **Checkout:** The CI/CD job clones the Salesforce source repository and this tool repository, placing the tool under `salesforce-cicd/`.
2. **Configure:** The job securely provides `auth_url` and sets `SF_TARGET_ENV`.
3. **Repository hygiene (optional):** Run `python .\salesforce-cicd\cicd.py hygiene` as an early gate that stops the pipeline when forbidden files are tracked in Git.
4. **Authenticate:** Run `python .\salesforce-cicd\cicd.py authenticate`.
5. **Prepare:** Run `python .\salesforce-cicd\cicd.py prepare`.
6. **Build UIBundles:** Run `python .\salesforce-cicd\cicd.py uibundle` (optionally with `--build-cache`). Skips cleanly when the project has no uiBundles.
7. **Validate:** Run `python .\salesforce-cicd\cicd.py validate` to perform a dry-run validation.
8. **Deploy:** After successful validation and any required approvals, run `python .\salesforce-cicd\cicd.py deploy`.

## 9. Responsibility boundary

- **CI/CD platform:** Checks out repositories, installs prerequisites (including Node.js when the project has uiBundles), persists the build-cache directory across runs when `--build-cache` is used, provides secrets, controls approvals, invokes stages, and reacts to exit codes.
- **Python workflow:** Implements reusable Salesforce authentication, preparation, validation, deployment, repository hygiene, UIBundle detection and build (with optional build caching), command execution, and supporting logic.
