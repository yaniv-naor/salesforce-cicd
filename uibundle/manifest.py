"""
UIBundle manifest.

Writes the result of UIBundle detection to a JSON manifest under the
shared runtime directory. The manifest is a runtime artifact: it is
regenerated on every run, is not a source of truth, and is not meant to
be committed.

Subsequent build steps read the manifest to know which applications to
build, so paths are stored relative to the project root using forward
slashes for portability between Windows and Linux.
"""

import json

from utils.runtime_paths import manifest_path


# Manifest format version, so that later readers can detect changes.
SCHEMA_VERSION = 1


def build_manifest(detection):
    """
    Build the manifest content from a detection result.

    Args:
        detection (dict):
            Result returned by detect_uibundles().

    Returns:
        dict:
            Manifest content including the schema version.
    """

    return {
        "schema_version": SCHEMA_VERSION,
        "uibundles_found": detection["uibundles_found"],
        "applications_found": detection["applications_found"],
        "count": detection["count"],
        "applications": detection["applications"],
    }


def write_manifest(detection):
    """
    Write the detection result to the runtime manifest file.

    Args:
        detection (dict):
            Result returned by detect_uibundles().

    Returns:
        Path:
            Path to the manifest file that was written.
    """

    manifest = build_manifest(detection)
    path = manifest_path()

    with path.open("w", encoding="utf-8") as manifest_file:
        json.dump(
            manifest,
            manifest_file,
            indent=2,
            ensure_ascii=False
        )

    return path
