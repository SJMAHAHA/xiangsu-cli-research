from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


def locate_runtime_scene(project_or_submission: Path) -> Path:
    candidates = [
        project_or_submission / "effect" / "scene.json",
        project_or_submission / "scene.json",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Runtime scene.json not found under: {project_or_submission}")


def read_instances(project_or_submission: Path) -> dict:
    scene_path = locate_runtime_scene(project_or_submission)
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    entities = []
    component_counts: Counter[str] = Counter()

    def visit(entity: dict, parent_path: str = "", index: int = 0) -> None:
        name = entity.get("name") or f"entity-{index}"
        entity_path = f"{parent_path}/{name}" if parent_path else name
        components = []
        for component_index, component in enumerate(entity.get("components", [])):
            extra = component.get("extra") or {}
            component_type = component.get("extraType") or extra.get("extraType") or "Unknown"
            component_counts[component_type] += 1
            components.append({
                "index": component_index,
                "type": component_type,
                "name": extra.get("name"),
                "extra": extra,
                "analytics": component.get("analyticsDetail", []),
                "business_tags": component.get("businessTag", []),
            })
        entities.append({
            "path": entity_path,
            "name": name,
            "components": components,
            "child_count": len(entity.get("children", [])),
        })
        for child_index, child in enumerate(entity.get("children", [])):
            visit(child, entity_path, child_index)

    for root_index, entity in enumerate(scene.get("entities", [])):
        visit(entity, "", root_index)
    return {
        "scene_path": str(scene_path),
        "version": scene.get("version"),
        "entity_count": len(entities),
        "component_count": sum(component_counts.values()),
        "component_types": dict(sorted(component_counts.items())),
        "entities": entities,
    }


def search_instances(index: dict, query: str) -> list[dict]:
    needle = query.lower()
    results = []
    for entity in index["entities"]:
        for component in entity["components"]:
            haystack = " ".join([
                entity["path"], component["type"], component.get("name") or "",
                " ".join(component["business_tags"]),
                " ".join(component["analytics"]),
            ]).lower()
            if needle in haystack:
                results.append({"entity_path": entity["path"], **component})
    return results


def attach_schema(index: dict, schema: dict) -> dict:
    by_component: dict[str, list[dict]] = {}
    for component in schema["components"]:
        by_component.setdefault(component["component"].lower(), []).extend(component["properties"])
    for entity in index["entities"]:
        for component in entity["components"]:
            candidates = {
                component["type"].lower(),
                f"{component['type']}v2".lower(),
                (component.get("extra", {}).get("extraType") or "").lower(),
            }
            matched = []
            for candidate in candidates:
                matched.extend(by_component.get(candidate, []))
            unique = {item["name"]: item for item in matched}
            component["schema_properties"] = list(unique.values())
            component["schema_property_count"] = len(unique)
    index["schema_matched_component_count"] = sum(
        1 for entity in index["entities"] for component in entity["components"]
        if component["schema_property_count"]
    )
    return index
