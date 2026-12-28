"""
Centralized runtime artifact paths.

All files generated during a CI/CD run (logs, the authenticated target
Org identifier, and build manifests) live under a single runtime
directory so that they are easy to locate and to exclude from Git.

The runtime directory is resolved relative to this tool's own location
rather than the Salesforce project root. The tool is always checked out
into a known directory, so this keeps every runtime artifact inside the
tool workspace regardless of the current working directory.
"""

from pathlib import Path


# Name of the directory that holds all runtime artifacts.
RUNTIME_DIR_NAME = ".runtime"


def _tool_dir():
    """
    Return the root directory of the CI/CD tool.

    This module lives in <tool-dir>/utils/, so the tool directory is the
    parent of the directory containing this file.
    """

    return Path(__file__).resolve().parent.parent


def runtime_dir():
    """
    Return the runtime artifact directory, creating it if needed.

    Returns:
        Path:
            Path to <tool-dir>/.runtime/.
    """

    directory = _tool_dir() / RUNTIME_DIR_NAME

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory


def target_org_path():
    """
    Return the path to the authenticated target Org identifier file.
    """

    return runtime_dir() / "target_org.txt"


def log_path():
    """
    Return the path to the CI/CD log file.
    """

    return runtime_dir() / "cicd.log"


def manifest_path():
    """
    Return the path to the UIBundle detection manifest.
    """

    return runtime_dir() / "uibundle-manifest.json"


def cache_dir():
    """
    Return the default UIBundle build-cache directory, creating it if needed.

    This is the fallback location used when the ``--build-cache`` flag is
    given without an explicit path. It lives under the runtime directory
    (``.runtime/cache``), which is already excluded from Git, so cached
    build output is never committed.

    Returns:
        Path:
            Path to <tool-dir>/.runtime/cache/.
    """

    directory = runtime_dir() / "cache"

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory
