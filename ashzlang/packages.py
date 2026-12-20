"""Project and local-package management for ASHZ.

ASHZ currently supports vendored local packages only. Remote registries are
intentionally not implied or contacted by these commands.
"""
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

MANIFEST = "ashz.json"
LOCKFILE = "ashz.lock"
PACKAGE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


class PackageError(Exception):
    pass


def _read_manifest(root):
    path = root / MANIFEST
    if not path.is_file():
        raise PackageError(f"No {MANIFEST} found. Run 'ashz init' first.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackageError(f"Cannot read {MANIFEST}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("dependencies", {}), dict):
        raise PackageError(f"{MANIFEST} must contain an object-valued 'dependencies' field.")
    data.setdefault("dependencies", {})
    for name, dependency in data["dependencies"].items():
        if not isinstance(name, str) or not PACKAGE_NAME.fullmatch(name):
            raise PackageError(f"{MANIFEST} contains an invalid dependency name: {name!r}.")
        expected_path = (Path("packages") / name).as_posix()
        if (
            not isinstance(dependency, dict)
            or dependency.get("type") != "path"
            or dependency.get("path") != expected_path
        ):
            raise PackageError(
                f"Dependency '{name}' must be a local path package at '{expected_path}'."
            )
    return data


def _write_json(path, data):
    """Atomically replace a JSON file so interrupted writes do not truncate it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(payload)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    except OSError as exc:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise PackageError(f"Cannot write {path.name}: {exc}") from exc


def _validate_lockfile(root, dependencies):
    """Validate an existing lockfile; missing files are accepted for legacy projects."""
    path = root / LOCKFILE
    if not path.exists():
        return
    try:
        lock = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackageError(f"Cannot read {LOCKFILE}: {exc}") from exc
    if (
        not isinstance(lock, dict)
        or lock.get("lockfile_version") != 1
        or not isinstance(lock.get("dependencies"), dict)
    ):
        raise PackageError(
            f"{LOCKFILE} must contain lockfile_version 1 and an object-valued dependencies field."
        )
    if lock["dependencies"] != dependencies:
        raise PackageError(
            f"{LOCKFILE} is out of sync with {MANIFEST}. Recreate it from the manifest before managing packages."
        )


def init_project(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / MANIFEST
    if manifest.exists():
        raise PackageError(f"{manifest} already exists.")
    project_name = root.name or "ashz-project"
    _write_json(manifest, {"name": project_name, "version": "0.1.0", "dependencies": {}})
    entry = root / "main.ashz"
    if not entry.exists():
        entry.write_text('show "Hello from ASHZ";\n', encoding="utf-8")
    (root / "packages").mkdir(exist_ok=True)
    _write_json(root / LOCKFILE, {"lockfile_version": 1, "dependencies": {}})
    return manifest


def add_local_package(root, name, source):
    if not PACKAGE_NAME.fullmatch(name):
        raise PackageError("Invalid package name. Use 1-64 letters, digits, '_' or '-' and start with a letter.")
    root = Path(root).resolve()
    data = _read_manifest(root)
    _validate_lockfile(root, data["dependencies"])
    source = Path(source).resolve()
    if not source.is_dir():
        raise PackageError(f"Local package directory not found: {source}")
    if not (source / "main.ashz").is_file():
        raise PackageError("A local package must contain main.ashz.")
    destination = (root / "packages" / name).resolve()
    try:
        destination.relative_to((root / "packages").resolve())
    except ValueError:
        raise PackageError("Package destination escapes the packages directory.")
    if destination.exists():
        raise PackageError(f"Package '{name}' is already installed.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    relative = (Path("packages") / name).as_posix()
    data["dependencies"][name] = {"type": "path", "path": relative}
    _write_json(root / MANIFEST, data)
    lock = {"lockfile_version": 1, "dependencies": data["dependencies"]}
    _write_json(root / LOCKFILE, lock)
    return destination


def list_packages(root):
    root = Path(root).resolve()
    data = _read_manifest(root)
    _validate_lockfile(root, data["dependencies"])
    return data["dependencies"]


def remove_package(root, name):
    if not isinstance(name, str) or not PACKAGE_NAME.fullmatch(name):
        raise PackageError("Invalid package name. Use 1-64 letters, digits, '_' or '-' and start with a letter.")
    root = Path(root).resolve()
    data = _read_manifest(root)
    _validate_lockfile(root, data["dependencies"])
    if name not in data["dependencies"]:
        raise PackageError(f"Package '{name}' is not listed in {MANIFEST}.")
    packages_root = (root / "packages").resolve()
    package_path = (packages_root / name).resolve()
    try:
        package_path.relative_to(packages_root)
    except ValueError:
        raise PackageError("Package path escapes the packages directory.")
    if package_path.exists():
        if not package_path.is_dir():
            raise PackageError(f"Installed package path is not a directory: {package_path}")
        shutil.rmtree(package_path)
    del data["dependencies"][name]
    _write_json(root / MANIFEST, data)
    _write_json(root / LOCKFILE, {"lockfile_version": 1, "dependencies": data["dependencies"]})
