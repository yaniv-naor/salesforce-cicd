"""
Repository hygiene check.

This stage inspects the Git repository of the consuming Salesforce
project and reports files that are tracked in Git but should not be,
such as dependency or build output directories.

The check is based on Git tracking (git ls-files), not on the physical
presence of directories in the working tree. A build output directory
created during a CI run is therefore not reported as long as it is not
tracked in Git.

The stage is report-only. It never deletes files and never modifies
the repository, .gitignore, or .forceignore.
"""

from utils.command_runner import run_command
from utils.exit_codes import CONFIGURATION_ERROR, HYGIENE_FAILED, SUCCESS
from utils.logger import get_logger


# Directory names that must never be tracked in Git.
#
# A tracked path is a violation when any of its path segments matches one
# of these names. This list is the extension point for future additions.
FORBIDDEN_PATH_NAMES = (
    "node_modules",
    "dist",
)


# Maximum number of offending paths displayed per forbidden name.
# The complete list is always written to the technical log file.
_MAX_DISPLAYED_PER_NAME = 20


def _list_tracked_files(project_root):
    """
    Return the files tracked by Git in the target project.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

    Returns:
        tuple[int, list[str]]:
            The Git command exit code and the list of tracked file paths
            (empty when the command failed).
    """

    command = [
        "git",
        "-C",
        str(project_root),
        "ls-files",
    ]

    result = run_command(command)

    if result.exit_code != SUCCESS:
        return result.exit_code, []

    tracked_files = [
        line.strip()
        for line in result.output.splitlines()
        if line.strip()
    ]

    return SUCCESS, tracked_files


def find_violations(tracked_files, forbidden_names=FORBIDDEN_PATH_NAMES):
    """
    Group tracked files that contain a forbidden path segment.

    A path is a violation when any of its segments equals a forbidden
    name. Git always reports paths with forward slashes.

    Args:
        tracked_files (list[str]):
            Paths reported by git ls-files.

        forbidden_names (tuple[str, ...]):
            Directory names that must not be tracked.

    Returns:
        dict[str, list[str]]:
            Mapping of each forbidden name to the tracked paths that
            contain it. Names without any match are omitted.
    """

    forbidden = set(forbidden_names)
    violations = {}

    for path in tracked_files:
        segments = path.split("/")

        for name in forbidden:
            if name in segments:
                violations.setdefault(name, []).append(path)

    return violations


def _report_violations(logger, violations):
    """
    Display the grouped hygiene violations.
    """

    logger.info(
        "Found tracked files that should not be committed:"
    )

    logger.info("")

    for name in sorted(violations):
        paths = violations[name]

        logger.info(
            f"  {name} ({len(paths)} file(s)):"
        )

        for path in paths[:_MAX_DISPLAYED_PER_NAME]:
            logger.info(
                f"    - {path}"
            )

        remaining = len(paths) - _MAX_DISPLAYED_PER_NAME

        if remaining > 0:
            logger.info(
                f"    ... and {remaining} more"
            )

        # The complete list is always available in the technical log.
        logger.debug(
            f"All tracked '{name}' paths: {paths}"
        )

        logger.info("")


def run_hygiene(project_root):
    """
    Run the repository hygiene check.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project to inspect.

    Returns:
        int:
            SUCCESS when no forbidden tracked files are found.
            HYGIENE_FAILED when violations are found.
            CONFIGURATION_ERROR when the Git repository cannot be read.
    """

    logger = get_logger()

    logger.info(
        "Checking for files that should not be tracked in Git..."
    )

    git_exit_code, tracked_files = _list_tracked_files(project_root)

    if git_exit_code != SUCCESS:
        logger.error(
            "Unable to read the Git repository. Make sure the command "
            "runs inside a valid Git repository."
        )

        return CONFIGURATION_ERROR

    violations = find_violations(tracked_files)

    if not violations:
        logger.info(
            "No forbidden tracked files were found."
        )

        return SUCCESS

    _report_violations(logger, violations)

    return HYGIENE_FAILED
