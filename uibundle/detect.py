"""
UIBundle detection.

Scans the Salesforce project's ``force-app`` directory for ``uiBundles``
folders and reports the applications found inside them.

Detection is filesystem-based and intentionally cheap: the scan is
limited to ``force-app``, heavy directories are pruned during the walk,
and the scan never descends into the application folders themselves
(their direct presence under ``uiBundles`` is all that matters).

This module performs detection only. It does not write files, log, run
commands, or install anything.
"""

import os


# Directory that contains the Multi-Framework applications.
UIBUNDLES_DIR_NAME = "uiBundles"


# Package directory scanned for uiBundles folders.
FORCE_APP_DIR_NAME = "force-app"


# Directory names that are never descended into during the scan.
# Pruning these keeps the scan fast even if a dependency or build output
# directory was accidentally committed.
EXCLUDED_DIR_NAMES = frozenset(
    {
        ".git",
        "node_modules",
        "dist",
        ".sf",
        ".sfdx",
    }
)


def _relative_path(path, project_root):
    """
    Return ``path`` relative to ``project_root`` using forward slashes.

    Forward slashes keep the manifest portable between Windows and Linux.
    """

    relative = os.path.relpath(path, project_root)

    return relative.replace(os.sep, "/")


def _find_applications(force_app_root, project_root):
    """
    Walk ``force-app`` and collect uiBundles applications.

    Args:
        force_app_root (str):
            Absolute path to the force-app directory.

        project_root (str):
            Absolute path to the project root, used for relative paths.

    Returns:
        tuple[bool, list[dict]]:
            Whether at least one uiBundles directory was found, and the
            list of applications ({"name", "path"}).
    """

    uibundles_found = False
    applications = {}

    for current_dir, subdirs, _files in os.walk(force_app_root):

        # Prune excluded directories from further descent.
        subdirs[:] = [
            name
            for name in subdirs
            if name not in EXCLUDED_DIR_NAMES
        ]

        if os.path.basename(current_dir) != UIBUNDLES_DIR_NAME:
            continue

        # This is a uiBundles directory.
        uibundles_found = True

        # Each direct subdirectory is an application. Direct files are
        # ignored because os.walk reports only directories in subdirs.
        for app_name in subdirs:
            app_path = _relative_path(
                os.path.join(current_dir, app_name),
                project_root
            )

            applications[app_path] = {
                "name": app_name,
                "path": app_path,
            }

        # Do not descend into the application folders themselves.
        subdirs[:] = []

    sorted_applications = [
        applications[path]
        for path in sorted(applications)
    ]

    return uibundles_found, sorted_applications


def detect_uibundles(project_root):
    """
    Detect uiBundles applications under the project's force-app directory.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

    Returns:
        dict:
            Detection result with the keys:
                uibundles_found (bool)
                applications_found (bool)
                count (int)
                applications (list[dict]): each {"name", "path"} with
                    path relative to project_root using forward slashes.
    """

    project_root = os.fspath(project_root)
    force_app_root = os.path.join(project_root, FORCE_APP_DIR_NAME)

    if not os.path.isdir(force_app_root):
        return {
            "uibundles_found": False,
            "applications_found": False,
            "count": 0,
            "applications": [],
        }

    uibundles_found, applications = _find_applications(
        force_app_root,
        project_root
    )

    return {
        "uibundles_found": uibundles_found,
        "applications_found": len(applications) > 0,
        "count": len(applications),
        "applications": applications,
    }
