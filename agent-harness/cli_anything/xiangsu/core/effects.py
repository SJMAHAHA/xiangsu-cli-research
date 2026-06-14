from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path


def load_graph(project_dir: Path) -> tuple[Path, dict]:
    graph_path = project_dir / "Graph/graph.json"
    if not graph_path.is_file():
        raise FileNotFoundError(f"Graph not found: {graph_path}")
    return graph_path, json.loads(graph_path.read_text(encoding="utf-8"))


def property_nodes(project_dir: Path) -> list[dict]:
    _, graph = load_graph(project_dir)
    results = []
    for container in graph.get("containers", []):
        for node in container.get("graph", {}).get("nodeList", []):
            if node.get("__class") != "PropertyNode":
                continue
            value_port = next(
                (port for port in node.get("inputPorts", []) if port.get("portName") == "Value"),
                None,
            )
            results.append({
                "id": node.get("__uniqueId"),
                "name": node.get("name"),
                "access": node.get("accessType"),
                "component": node.get("extraType"),
                "component_guid": node.get("pinObjectGuid"),
                "property": node.get("property"),
                "value_type": node.get("pinData", {}).get("valueType"),
                "display_name": node.get("pinData", {}).get("propertyDisplayName"),
                "value": value_port.get("portValue") if value_port else None,
            })
    return results


def set_property_node(project_dir: Path, node_id: str, value, backup: bool = True) -> dict:
    graph_path, graph = load_graph(project_dir)
    target = None
    for container in graph.get("containers", []):
        for node in container.get("graph", {}).get("nodeList", []):
            if node.get("__class") == "PropertyNode" and node.get("__uniqueId") == node_id:
                target = node
                break
    if not target:
        raise KeyError(f"Property node not found: {node_id}")
    if target.get("accessType") != "SETTER":
        raise ValueError("Only SETTER property nodes can be written")
    value_port = next(
        (port for port in target.get("inputPorts", []) if port.get("portName") == "Value"),
        None,
    )
    if not value_port or not isinstance(value_port.get("portValue"), dict):
        raise ValueError("Property node has no writable Value port")
    old_value = value_port["portValue"].get("value")
    if backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(graph_path, graph_path.with_name(f"graph.json.backup-{stamp}"))
    value_port["portValue"]["value"] = value
    graph_path.write_text(
        json.dumps(graph, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return {"node_id": node_id, "old_value": old_value, "new_value": value, "path": str(graph_path)}


def parse_json_value(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw
