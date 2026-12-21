"""
UIBundle stage orchestration.

Coordinates UIBundle detection and manifest writing, and reports a
readable summary to the console.

At this stage the runner performs detection and manifest writing only.
Node setup and npm build steps are added in a later stage.
"""

from utils.exit_codes import SUCCESS
from utils.logger import get_logger

from uibundle.detect import detect_uibundles
from uibundle.manifest import write_manifest


def _report_detection(logger, detection):
    """
    Display a readable summary of the detection result.
    """

    if not detection["applications_found"]:
        logger.info(
            "No uiBundles directory or no applications found."
        )
        return

    logger.info(
        f"Found {detection['count']} application(s):"
    )

    for application in detection["applications"]:
        logger.info(
            f"  - {application['name']} ({application['path']})"
        )


def run_uibundle(project_root):
    """
    Run UIBundle detection and write the manifest.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

    Returns:
        int:
            SUCCESS once detection and manifest writing complete.
    """

    logger = get_logger()

    logger.info(
        "Scanning force-app for uiBundles..."
    )

    detection = detect_uibundles(project_root)

    _report_detection(logger, detection)

    manifest_file = write_manifest(detection)

    logger.info(
        f"Manifest written: {manifest_file}"
    )

    # --- TEMPORARY (remove after pipeline validation) ---
    # Print the manifest content so the result can be inspected directly
    # in the CI logs while this stage is being validated.
    logger.info(
        "Manifest content:"
    )
    logger.info(
        manifest_file.read_text(encoding="utf-8")
    )
    # --- END TEMPORARY ---

    return SUCCESS
