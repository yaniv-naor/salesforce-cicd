"""
UIBundle build and output verification.

Builds each detected UIBundle application by running ``npm ci`` followed
by ``npm run build`` inside the application directory, then verifies that
the expected output directory was produced and is not empty.

Node.js itself is not installed here. Providing Node is the
responsibility of the CI platform, consistent with how the Salesforce
CLI and Python are provided. This module only runs npm.
"""

import json
import os

from utils.command_runner import run_command
from utils.exit_codes import SUCCESS
from utils.logger import get_logger


# Default build output directory when ui-bundle.json does not specify one.
OUTPUT_DIR_DEFAULT = "dist"


# Optional per-application configuration file.
UI_BUNDLE_CONFIG = "ui-bundle.json"


# Per-step result markers.
STATUS_SUCCESS = "SUCCESS"
STATUS_FAILED = "FAILED"
STATUS_NOT_RUN = "NOT RUN"
STATUS_CACHED = "CACHED (reused)"


class ApplicationBuildResult:
    """Result of building a single UIBundle application."""

    def __init__(self, name, path, output_dir):
        self.name = name
        self.path = path
        self.output_dir = output_dir
        self.npm_ci = STATUS_NOT_RUN
        self.npm_build = STATUS_NOT_RUN
        self.verify = STATUS_NOT_RUN
        self.error_output = ""

        # Neutral metadata set by the optional build cache when the
        # output was reused instead of rebuilt. build.py itself does not
        # read or act on this; it only lets the summary report the reuse.
        self.from_cache = False

    @property
    def succeeded(self):
        if self.from_cache:
            return self.verify == STATUS_SUCCESS

        return (
            self.npm_ci == STATUS_SUCCESS
            and self.npm_build == STATUS_SUCCESS
            and self.verify == STATUS_SUCCESS
        )


def _read_output_dir(app_dir):
    """
    Return the build output directory configured for an application.

    Reads the optional ui-bundle.json. Falls back to the default output
    directory when the file is missing, invalid, or has no outputDir.
    """

    config_file = os.path.join(app_dir, UI_BUNDLE_CONFIG)

    if not os.path.isfile(config_file):
        return OUTPUT_DIR_DEFAULT

    try:
        with open(config_file, "r", encoding="utf-8") as handle:
            config = json.load(handle)
    except (ValueError, OSError):
        return OUTPUT_DIR_DEFAULT

    output_dir = config.get("outputDir") if isinstance(config, dict) else None

    if isinstance(output_dir, str) and output_dir.strip():
        return output_dir.strip()

    return OUTPUT_DIR_DEFAULT


def _output_is_present(output_path):
    """Return True when the output directory exists and contains a file."""

    if not os.path.isdir(output_path):
        return False

    for _root, _dirs, files in os.walk(output_path):
        if files:
            return True

    return False


def build_application(project_root, application):
    """
    Build a single UIBundle application.

    Runs ``npm ci`` and, on success, ``npm run build`` inside the
    application directory, then verifies the output directory.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

        application (dict):
            Application entry from the manifest ({"name", "path"}).

    Returns:
        ApplicationBuildResult:
            Per-step result for the application.
    """

    app_dir = os.path.join(os.fspath(project_root), application["path"])

    result = ApplicationBuildResult(
        name=application["name"],
        path=application["path"],
        output_dir=_read_output_dir(app_dir),
    )

    install = run_command(["npm", "ci"], cwd=app_dir)

    if install.exit_code != SUCCESS:
        result.npm_ci = STATUS_FAILED
        result.error_output = install.output
        return result

    result.npm_ci = STATUS_SUCCESS

    build = run_command(["npm", "run", "build"], cwd=app_dir)

    if build.exit_code != SUCCESS:
        result.npm_build = STATUS_FAILED
        result.error_output = build.output
        return result

    result.npm_build = STATUS_SUCCESS

    output_path = os.path.join(app_dir, result.output_dir)

    if _output_is_present(output_path):
        result.verify = STATUS_SUCCESS
    else:
        result.verify = STATUS_FAILED
        result.error_output = (
            f"Expected build output directory '{result.output_dir}' was "
            "not found or is empty."
        )

    return result


def build_applications(project_root, applications, build_one=None):
    """
    Build every application, continuing past failures.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

        applications (list[dict]):
            Application entries from the manifest.

        build_one (callable | None):
            Function ``(project_root, application) -> ApplicationBuildResult``
            used to produce each application's result. Defaults to the
            plain :func:`build_application`. The optional build cache
            injects a wrapper here; this module stays unaware of caching.

    Returns:
        list[ApplicationBuildResult]:
            One result per application, in input order.
    """

    logger = get_logger()
    results = []
    total = len(applications)

    if build_one is None:
        build_one = build_application

    for index, application in enumerate(applications, start=1):

        logger.info(
            f"[{index}/{total}] {application['name']}"
        )

        result = build_one(project_root, application)

        _report_application(logger, result)

        results.append(result)

    return results


def _report_application(logger, result):
    """Display the per-step outcome of a single application build."""

    logger.info(
        f"  npm ci ......................... {result.npm_ci}"
    )
    logger.info(
        f"  npm run build .................. {result.npm_build}"
    )
    logger.info(
        f"  Verify output ({result.output_dir}) ....... {result.verify}"
    )

    if not result.succeeded and result.error_output:
        logger.error(
            f"  Error output for {result.name}:"
        )
        logger.error(
            result.error_output
        )
