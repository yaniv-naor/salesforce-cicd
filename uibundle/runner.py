"""
UIBundle stage orchestration.

Coordinates UIBundle detection, manifest writing, and the per-application
npm build, and reports a readable summary to the console.

When no applications are found the stage skips the build successfully,
so projects without uiBundles incur no Node or npm work.
"""

from utils.exit_codes import SUCCESS, UIBUNDLE_BUILD_FAILED
from utils.logger import get_logger

from uibundle.build import build_applications
from uibundle.cache import make_cached_builder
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


def _report_build_summary(logger, results):
    """Display the aggregate build summary."""

    successful = sum(1 for result in results if result.succeeded)
    failed = len(results) - successful

    logger.info("")
    logger.info(
        "UIBUNDLE BUILD SUMMARY"
    )
    logger.info(
        f"  Applications: {len(results)}"
    )
    logger.info(
        f"  Successful:   {successful}"
    )
    logger.info(
        f"  Failed:       {failed}"
    )


def run_uibundle(project_root, cache_root=None):
    """
    Run UIBundle detection, write the manifest, and build the applications.

    Args:
        project_root (str | Path):
            Root directory of the Salesforce project.

        cache_root (str | os.PathLike | None):
            Root directory of the build cache when the ``--build-cache``
            flag was given, otherwise None. When set, each application's
            built output is reused across runs if its source is unchanged.

    Returns:
        int:
            SUCCESS when no applications are found or all applications
            build and verify successfully. UIBUNDLE_BUILD_FAILED when one
            or more applications fail.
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

    # No applications: skip Node and npm entirely.
    if not detection["applications_found"]:
        return SUCCESS

    if cache_root is not None:
        logger.info(
            f"Build cache: enabled ({cache_root})"
        )
        build_one = make_cached_builder(cache_root)
    else:
        logger.info(
            "Build cache: disabled"
        )
        build_one = None

    logger.info("")

    results = build_applications(
        project_root,
        detection["applications"],
        build_one=build_one
    )

    _report_build_summary(logger, results)

    if all(result.succeeded for result in results):
        return SUCCESS

    return UIBUNDLE_BUILD_FAILED
