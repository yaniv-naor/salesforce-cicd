"""
UIBundle build cache.

Lets the ``uibundle`` command reuse a previously built ``dist`` when an
application's source has not changed, instead of running ``npm ci`` and
``npm run build`` again.

All of the decision logic lives here, in the tool, so it is identical on
every CI/CD platform. The only platform-specific piece is persisting the
cache directory across runs, which the pipeline does with its own native
cache mechanism. Nothing here is specific to any CI provider.

This module is optional: it is used only when the ``--build-cache`` flag
is given. Without it, builds always run from scratch.
"""

import hashlib
import os
import shutil

from utils.logger import get_logger

from uibundle.build import (
    ApplicationBuildResult,
    STATUS_CACHED,
    STATUS_FAILED,
    STATUS_SUCCESS,
    _output_is_present,
    _read_output_dir,
    build_application,
)


# Directory names never included in an application's source hash. These
# are build inputs we do not track (node_modules is derived from the
# lockfile) or build outputs (dist). A caller may pass a different set,
# for example to also exclude a custom output directory.
EXCLUDED_DIR_NAMES = ("node_modules", "dist", ".git")


# Size of the chunks used when reading file content into the hash.
_READ_CHUNK_SIZE = 65536


def source_hash(app_dir, exclude_dirs=EXCLUDED_DIR_NAMES):
    """
    Compute a deterministic hash of an application's source files.

    The hash covers both the relative path and the exact byte content of
    every source file under ``app_dir``, excluding the directories named
    in ``exclude_dirs``. Identical source always yields the same hash;
    any change to content, a file name, or the set of files yields a
    different hash. The result is used as the cache key (the name of the
    directory under which that build's output is stored).

    Determinism notes:
        - Files are read in binary mode, so CRLF/LF differences are not
          normalized away and are reflected faithfully.
        - The file list is sorted, so filesystem walk order does not
          affect the result.
        - Relative paths use forward slashes, so the hash is stable
          across Windows and Linux.

    Args:
        app_dir (str | os.PathLike):
            Directory of the application whose source is hashed.

        exclude_dirs (Iterable[str]):
            Directory names to prune at any depth. Defaults to
            ``EXCLUDED_DIR_NAMES``.

    Returns:
        str:
            Hexadecimal SHA-256 digest of the application's source.
    """

    app_dir = os.fspath(app_dir)
    excluded = set(exclude_dirs)

    relative_paths = []

    for root, dirs, files in os.walk(app_dir):

        # Prune excluded directories in place so os.walk does not
        # descend into them.
        dirs[:] = [name for name in dirs if name not in excluded]

        for file_name in files:
            absolute = os.path.join(root, file_name)
            relative = os.path.relpath(absolute, app_dir)
            relative_paths.append(relative.replace(os.sep, "/"))

    relative_paths.sort()

    digest = hashlib.sha256()

    for relative in relative_paths:

        # Feed the path and content with explicit separators so that the
        # boundary between entries is unambiguous.
        digest.update(relative.encode("utf-8"))
        digest.update(b"\x00")

        absolute = os.path.join(app_dir, relative.replace("/", os.sep))

        with open(absolute, "rb") as handle:
            while True:
                chunk = handle.read(_READ_CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)

        digest.update(b"\x00")

    return digest.hexdigest()


def _app_key(application):
    """
    Return a unique, readable cache folder name for an application.

    Combines the application name (for readability) with a short hash of
    its path (for uniqueness), so two applications that share a name in
    different uiBundles directories never collide.
    """

    path_hash = hashlib.sha256(
        application["path"].encode("utf-8")
    ).hexdigest()[:8]

    return f"{application['name']}-{path_hash}"


def _exclude_for_output(output_dir):
    """
    Return the directory names to exclude when hashing source.

    Always excludes the defaults, plus the top segment of the build
    output directory so that a produced build never changes the hash of
    its own source.
    """

    output_top = output_dir.replace("\\", "/").split("/")[0]

    return EXCLUDED_DIR_NAMES + (output_top,)


def _lookup(cache_root, application, app_source_hash):
    """
    Return the cached output directory for a hash, or None (HIT/MISS).
    """

    entry = os.path.join(
        os.fspath(cache_root),
        _app_key(application),
        app_source_hash
    )

    if os.path.isdir(entry) and _output_is_present(entry):
        return entry

    return None


def _restore(entry, destination):
    """
    Copy a cached output directory into the application (HIT).

    Replaces any existing destination so the restored output is exact.
    """

    if os.path.isdir(destination):
        shutil.rmtree(destination)

    shutil.copytree(entry, destination)


def _store(cache_root, application, app_source_hash, source_output):
    """
    Save a freshly built output directory into the cache (MISS).

    Keeps only the latest build per application: any previous entries
    for this application are removed before the new one is written.
    """

    app_root = os.path.join(
        os.fspath(cache_root),
        _app_key(application)
    )

    if os.path.isdir(app_root):
        shutil.rmtree(app_root)

    entry = os.path.join(app_root, app_source_hash)

    shutil.copytree(source_output, entry)


def make_cached_builder(cache_root):
    """
    Return a build function that reuses cached output when possible.

    The returned callable has the same signature as
    :func:`uibundle.build.build_application` and is injected into
    :func:`uibundle.build.build_applications`. For each application it:

    1. Computes the source hash.
    2. On a cache hit, restores the stored output and skips npm.
    3. On a miss, builds normally and stores the output on success.

    All cache operations degrade gracefully: any cache failure is logged
    as a warning and the application is built from scratch, so a cache
    problem never fails the pipeline.

    Args:
        cache_root (str | os.PathLike):
            Root directory of the build cache.

    Returns:
        callable:
            A ``(project_root, application) -> ApplicationBuildResult``
            function.
    """

    logger = get_logger()

    def cached_build(project_root, application):

        app_dir = os.path.join(
            os.fspath(project_root),
            application["path"]
        )

        output_dir = _read_output_dir(app_dir)
        output_path = os.path.join(app_dir, output_dir)

        # Fingerprint the source. A failure here just means we build.
        try:
            app_source_hash = source_hash(
                app_dir,
                exclude_dirs=_exclude_for_output(output_dir)
            )
        except OSError as error:
            logger.warning(
                f"  Build cache: could not fingerprint "
                f"{application['name']} ({error}); building from scratch."
            )
            return build_application(project_root, application)

        # HIT: restore and skip npm.
        hit = _lookup(cache_root, application, app_source_hash)

        if hit is not None:
            try:
                _restore(hit, output_path)

                result = ApplicationBuildResult(
                    name=application["name"],
                    path=application["path"],
                    output_dir=output_dir,
                )
                result.from_cache = True
                result.npm_ci = STATUS_CACHED
                result.npm_build = STATUS_CACHED

                if _output_is_present(output_path):
                    result.verify = STATUS_SUCCESS
                    logger.info(
                        f"  Build cache: HIT ({app_source_hash[:12]}) "
                        "- reused, skipped npm."
                    )
                    return result

                result.verify = STATUS_FAILED
                logger.warning(
                    "  Build cache: restored output missing; "
                    "building from scratch."
                )

            except (OSError, shutil.Error) as error:
                logger.warning(
                    f"  Build cache: restore failed ({error}); "
                    "building from scratch."
                )

        else:
            logger.info(
                f"  Build cache: MISS ({app_source_hash[:12]}) - building."
            )

        # MISS (or restore failure): build, then store on success.
        result = build_application(project_root, application)

        if result.succeeded:
            try:
                _store(
                    cache_root,
                    application,
                    app_source_hash,
                    output_path
                )
                logger.info(
                    f"  Build cache: stored ({app_source_hash[:12]})."
                )
            except (OSError, shutil.Error) as error:
                logger.warning(
                    f"  Build cache: store failed ({error}); "
                    "continuing without caching this build."
                )

        return result

    return cached_build
