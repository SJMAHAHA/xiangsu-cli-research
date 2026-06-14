from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path


def project_kind(project_dir: Path) -> str:
    parts = project_dir.parts
    if "ProjectCreatedTmp" in parts:
        return "editable"
    if "Submit" in parts:
        return "submission"
    if "Backup" in parts:
        return "backup"
    return "other"


def discover_projects(support_dir: Path) -> list[dict]:
    if not support_dir.exists():
        return []
    results = []
    for metadata_path in support_dir.rglob("effect.dyehpj"):
        project_dir = metadata_path.parent
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            metadata = {}
        results.append({
            "name": metadata.get("name", project_dir.name),
            "path": str(project_dir),
            "kind": project_kind(project_dir),
            "version": metadata.get("version"),
            "project_id": metadata.get("projectID"),
            "modified": metadata_path.stat().st_mtime,
        })
    return sorted(results, key=lambda item: item["modified"], reverse=True)


def resolve_project(support_dir: Path, value: str | None = None) -> Path:
    if value:
        direct = Path(value).expanduser().resolve()
        if (direct / "effect.dyehpj").is_file():
            return direct
        matches = [
            Path(item["path"]) for item in discover_projects(support_dir)
            if item["name"] == value or Path(item["path"]).name == value
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(f"Multiple projects match {value!r}; use an absolute path")
        raise FileNotFoundError(f"Project not found: {value}")
    projects = discover_projects(support_dir)
    if not projects:
        raise FileNotFoundError("No Xiangsu projects found")
    editable = next((item for item in projects if item["kind"] == "editable"), projects[0])
    return Path(editable["path"])


def inspect_project(project_dir: Path) -> dict:
    metadata_path = project_dir / "effect.dyehpj"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    files = [path for path in project_dir.rglob("*") if path.is_file()]
    extensions: dict[str, int] = {}
    for file_path in files:
        suffix = file_path.suffix or "(none)"
        extensions[suffix] = extensions.get(suffix, 0) + 1
    return {
        "name": metadata.get("name", project_dir.name),
        "path": str(project_dir),
        "kind": project_kind(project_dir),
        "version": metadata.get("version"),
        "tool_name": metadata.get("toolName"),
        "project_id": metadata.get("projectID"),
        "file_count": len(files),
        "size_bytes": sum(path.stat().st_size for path in files),
        "extensions": extensions,
    }


def validate_project(project_dir: Path) -> dict:
    issues = []
    kind = project_kind(project_dir)
    required = ["effect.dyehpj"]
    if kind != "submission":
        required.append("Assets/main.scene")
    for relative in required:
        if not (project_dir / relative).is_file():
            issues.append(f"Missing {relative}")
    metadata_path = project_dir / "effect.dyehpj"
    if metadata_path.is_file():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if not metadata.get("projectID"):
                issues.append("effect.dyehpj missing projectID")
            if not metadata.get("version"):
                issues.append("effect.dyehpj missing version")
        except json.JSONDecodeError as exc:
            issues.append(f"Invalid effect.dyehpj JSON: {exc}")
    for json_path in project_dir.rglob("*.json"):
        if "__MACOSX" in json_path.parts or json_path.name.startswith("._"):
            continue
        try:
            json.loads(json_path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            issues.append(f"Invalid JSON {json_path.relative_to(project_dir)}: {exc}")
    return {"path": str(project_dir), "valid": not issues, "issues": issues}


def copy_project(project_dir: Path, destination: Path) -> dict:
    destination = destination.expanduser().resolve()
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(project_dir, destination)
    return {"source": str(project_dir), "destination": str(destination)}


def default_backup_path(project_dir: Path, root: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return root / f"{project_dir.name}-{stamp}"


def _hash_file(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def project_diff(left: Path, right: Path) -> dict:
    def manifest(root: Path) -> dict[str, dict]:
        return {
            str(path.relative_to(root)): {"size": path.stat().st_size, "sha256": _hash_file(path)}
            for path in root.rglob("*") if path.is_file()
        }

    left_files, right_files = manifest(left), manifest(right)
    added, removed, changed = [], [], []
    for relative in sorted(set(left_files) | set(right_files)):
        if relative not in left_files:
            added.append(relative)
        elif relative not in right_files:
            removed.append(relative)
        elif left_files[relative]["sha256"] != right_files[relative]["sha256"]:
            changed.append({
                "path": relative,
                "left_size": left_files[relative]["size"],
                "right_size": right_files[relative]["size"],
            })
    return {"left": str(left), "right": str(right), "added": added, "removed": removed, "changed": changed}
