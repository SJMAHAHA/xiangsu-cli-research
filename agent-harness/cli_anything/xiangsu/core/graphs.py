from __future__ import annotations

import copy
import json
import shutil
import uuid
from collections import Counter
from pathlib import Path

from .effects import load_graph


def _main_graph(project_dir: Path) -> tuple[Path, dict]:
    graph_path, document = load_graph(project_dir)
    containers = document.get("containers", [])
    if not containers:
        raise ValueError(f"No graph containers found: {graph_path}")
    return graph_path, containers[0]["graph"]


def _node_summary(node: dict) -> dict:
    return {
        "id": node.get("__uniqueId"),
        "class": node.get("__class"),
        "name": node.get("name"),
        "node_name": node.get("nodeName"),
        "category": node.get("category"),
        "input_count": len(node.get("inputPorts", [])),
        "output_count": len(node.get("outputPorts", [])),
        "error": bool(node.get("error")),
    }


def graph_nodes(project_dir: Path, query: str | None = None) -> list[dict]:
    _, graph = _main_graph(project_dir)
    results = [_node_summary(node) for node in graph.get("nodeList", [])]
    if query:
        needle = query.casefold()
        results = [
            node for node in results
            if needle in json.dumps(node, ensure_ascii=False).casefold()
        ]
    return results


def graph_node_details(project_dir: Path, query: str) -> list[dict]:
    _, graph = _main_graph(project_dir)
    needle = query.casefold()
    results = []
    for node in graph.get("nodeList", []):
        if needle not in str(node.get("__uniqueId", "")).casefold() and needle not in str(
            node.get("name", "")
        ).casefold():
            continue
        results.append({
            **_node_summary(node),
            "inputs": [_port_detail(port) for port in node.get("inputPorts", [])],
            "outputs": [_port_detail(port) for port in node.get("outputPorts", [])],
        })
    return results


def graph_ports(
    project_dir: Path,
    flow: str | None = None,
    direction: str | None = None,
    unconnected: bool = False,
) -> list[dict]:
    _, graph = _main_graph(project_dir)
    results = []
    for node in graph.get("nodeList", []):
        for port_direction in ("inputPorts", "outputPorts"):
            for port in node.get(port_direction, []):
                port_flow = "control" if port.get("type") == "CONTROL" else "data"
                connected = bool(port.get("refEdgeIds"))
                if flow and flow != port_flow:
                    continue
                if direction and direction != port_direction:
                    continue
                if unconnected and connected:
                    continue
                results.append({
                    "id": port.get("__uniqueId"),
                    "node_id": node.get("__uniqueId"),
                    "node": node.get("name"),
                    "name": port.get("portName"),
                    "flow": port_flow,
                    "direction": port_direction,
                    "connected": connected,
                    "edge_ids": port.get("refEdgeIds", []),
                    "value_type": port.get("valueTypeName"),
                })
    return results


def set_graph_port_value(
    project_dir: Path,
    node_query: str,
    port_name: str,
    value,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    exact_id = [
        node for node in graph.get("nodeList", [])
        if node.get("__uniqueId") == node_query
    ]
    candidates = exact_id or [
        node for node in graph.get("nodeList", [])
        if node.get("name") == node_query
    ]
    if not candidates:
        raise ValueError(f"No graph node matched exactly: {node_query}")
    if len(candidates) != 1:
        ids = ", ".join(str(node.get("__uniqueId")) for node in candidates)
        raise ValueError(f"Node name is ambiguous; use an exact node ID: {ids}")
    node = candidates[0]
    ports = [
        port for direction in ("inputPorts", "outputPorts")
        for port in node.get(direction, [])
        if port.get("portName") == port_name
    ]
    if len(ports) != 1:
        raise ValueError(
            f"Expected one port named {port_name!r} on node {node_query!r}; found {len(ports)}"
        )
    port = ports[0]
    port_value = port.get("portValue")
    if not isinstance(port_value, dict) or "value" not in port_value:
        raise ValueError(f"Port does not contain an editable literal value: {port_name}")
    old_value = port_value["value"]
    _validate_literal_type(port_value.get("type"), value)
    result = {
        "path": str(graph_path),
        "node_id": node.get("__uniqueId"),
        "node": node.get("name"),
        "port": port_name,
        "value_type": port_value.get("type"),
        "old_value": old_value,
        "new_value": value,
        "changed": old_value != value,
        "applied": apply,
    }
    if not apply or old_value == value:
        return result
    port_value["value"] = value
    if backup:
        stamp = int(time.time() * 1000)
        backup_path = graph_path.with_name(f"graph.json.backup-{stamp}")
        shutil.copy2(graph_path, backup_path)
        result["backup_path"] = str(backup_path)
    _write_graph_document(graph_path, document)
    return result


def rewire_graph_edge_target(
    project_dir: Path,
    edge_id: str,
    target_port_id: str,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    edges = [edge for edge in graph.get("edgeList", []) if edge.get("__uniqueId") == edge_id]
    if len(edges) != 1:
        raise ValueError(f"Expected one exact edge ID {edge_id}; found {len(edges)}")
    edge = edges[0]
    ports = _port_index(graph)
    source = ports.get(edge.get("sourcePortId"))
    old_target = ports.get(edge.get("targetPortId"))
    new_target = ports.get(target_port_id)
    if not source or not old_target or not new_target:
        raise ValueError("Edge source, existing target, and new target ports must all exist")
    if new_target["direction"] != "inputPorts":
        raise ValueError("New edge target must be an input port")
    if source["port"].get("type") != new_target["port"].get("type"):
        raise ValueError(
            f"Port type mismatch: {source['port'].get('type')} -> {new_target['port'].get('type')}"
        )
    if (
        source["port"].get("type") == "DATA"
        and source["port"].get("valueTypeName") != new_target["port"].get("valueTypeName")
    ):
        raise ValueError(
            "Data value type mismatch: "
            f"{source['port'].get('valueTypeName')} -> {new_target['port'].get('valueTypeName')}"
        )
    existing_refs = new_target["port"].get("refEdgeIds", [])
    if existing_refs and edge_id not in existing_refs:
        raise ValueError(f"New target port is already connected: {existing_refs}")
    old_target_id = edge.get("targetPortId")
    changed = old_target_id != target_port_id
    if changed and source["port"].get("type") == "CONTROL" and _would_create_control_cycle(
        graph, source["node"].get("__uniqueId"), new_target["node"].get("__uniqueId"), edge_id,
    ):
        raise ValueError("Rewiring would create a control-flow cycle")
    result = {
        "path": str(graph_path),
        "edge_id": edge_id,
        "flow": "control" if source["port"].get("type") == "CONTROL" else "data",
        "source": _indexed_port_summary(source),
        "old_target": _indexed_port_summary(old_target),
        "new_target": _indexed_port_summary(new_target),
        "changed": changed,
        "applied": apply,
    }
    if not apply or not changed:
        return result
    _remove_edge_ref(old_target["port"], edge_id)
    _add_edge_ref(new_target["port"], edge_id)
    edge["targetPortId"] = target_port_id
    if new_target["port"].get("centerPosition") is not None:
        edge["targetPortPosition"] = new_target["port"]["centerPosition"]
    if backup:
        stamp = int(time.time() * 1000)
        backup_path = graph_path.with_name(f"graph.json.backup-{stamp}")
        shutil.copy2(graph_path, backup_path)
        result["backup_path"] = str(backup_path)
    _write_graph_document(graph_path, document)
    return result


def clone_graph_node(
    project_dir: Path,
    node_id: str,
    name: str | None = None,
    offset_x: float = 260,
    offset_y: float = 180,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    node = _exact_node(graph, node_id)
    if not node.get("cloneable"):
        raise ValueError(f"Node is not cloneable: {node_id}")
    if node.get("__class") in {"Group", "TemplateGroup", "VariableNode"} or node.get("subContainer"):
        raise ValueError("Safe cloning currently excludes groups, subgraphs, and variable nodes")
    cloned = copy.deepcopy(node)
    id_map = _refresh_object_ids(cloned)
    _replace_mapped_references(cloned, id_map)
    _disconnect_node(cloned)
    _offset_node(cloned, offset_x, offset_y)
    if name:
        if not cloned.get("renamable"):
            raise ValueError("This node type cannot be renamed")
        cloned["name"] = name
    result = {
        "path": str(graph_path),
        "source_node": _node_summary(node),
        "cloned_node": _node_summary(cloned),
        "port_id_map": {
            old_id: new_id for old_id, new_id in id_map.items()
            if old_id != node.get("__uniqueId") and old_id != node.get("_IdentityId")
        },
        "offset": {"x": offset_x, "y": offset_y},
        "applied": apply,
    }
    if not apply:
        return result
    graph.setdefault("nodeList", []).append(cloned)
    if backup:
        result["backup_path"] = _backup_graph(graph_path)
    _write_graph_document(graph_path, document)
    return result


def connect_graph_ports(
    project_dir: Path,
    source_port_id: str,
    target_port_id: str,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    ports = _port_index(graph)
    source = ports.get(source_port_id)
    target = ports.get(target_port_id)
    if not source or not target:
        raise ValueError("Source and target ports must both exist")
    if source["direction"] != "outputPorts" or target["direction"] != "inputPorts":
        raise ValueError("Connections require an output source and input target")
    if source["port"].get("type") != target["port"].get("type"):
        raise ValueError(
            f"Port type mismatch: {source['port'].get('type')} -> {target['port'].get('type')}"
        )
    if (
        source["port"].get("type") == "DATA"
        and source["port"].get("valueTypeName") != target["port"].get("valueTypeName")
    ):
        raise ValueError(
            "Data value type mismatch: "
            f"{source['port'].get('valueTypeName')} -> {target['port'].get('valueTypeName')}"
        )
    if target["port"].get("refEdgeIds"):
        raise ValueError(f"Target port is already connected: {target['port'].get('refEdgeIds')}")
    if (
        source["port"].get("type") == "CONTROL"
        and _would_create_control_cycle(
            graph, source["node"].get("__uniqueId"), target["node"].get("__uniqueId"), "",
        )
    ):
        raise ValueError("Connection would create a control-flow cycle")
    edge_id = str(uuid.uuid4())
    edge = _new_edge(graph, edge_id, source_port_id, target_port_id, source, target)
    result = {
        "path": str(graph_path),
        "edge_id": edge_id,
        "flow": "control" if source["port"].get("type") == "CONTROL" else "data",
        "source": _indexed_port_summary(source),
        "target": _indexed_port_summary(target),
        "applied": apply,
    }
    if not apply:
        return result
    graph.setdefault("edgeList", []).append(edge)
    _add_edge_ref(source["port"], edge_id)
    _add_edge_ref(target["port"], edge_id)
    if backup:
        result["backup_path"] = _backup_graph(graph_path)
    _write_graph_document(graph_path, document)
    return result


def delete_graph_node(
    project_dir: Path,
    node_id: str,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    node = _exact_node(graph, node_id)
    if not node.get("deletable"):
        raise ValueError(f"Node is not deletable: {node_id}")
    if node.get("__class") in {"Group", "TemplateGroup", "VariableNode"} or node.get("subContainer"):
        raise ValueError("Safe deletion currently excludes groups, subgraphs, and variable nodes")
    edge_ids = {
        edge_id
        for direction in ("inputPorts", "outputPorts")
        for port in node.get(direction, [])
        for edge_id in port.get("refEdgeIds", [])
    }
    if edge_ids:
        raise ValueError(f"Node must be disconnected before deletion: {sorted(edge_ids)}")
    result = {
        "path": str(graph_path),
        "node": _node_summary(node),
        "applied": apply,
    }
    if not apply:
        return result
    graph["nodeList"] = [
        item for item in graph.get("nodeList", []) if item.get("__uniqueId") != node_id
    ]
    if backup:
        result["backup_path"] = _backup_graph(graph_path)
    _write_graph_document(graph_path, document)
    return result


def disconnect_graph_edge(
    project_dir: Path,
    edge_id: str,
    apply: bool = False,
    backup: bool = True,
) -> dict:
    graph_path, document = load_graph(project_dir)
    graph = document.get("containers", [{}])[0].get("graph", {})
    edge = _exact_edge(graph, edge_id)
    ports = _port_index(graph)
    source = ports.get(edge.get("sourcePortId"))
    target = ports.get(edge.get("targetPortId"))
    if not source or not target:
        raise ValueError("Edge source and target ports must both exist")
    result = {
        "path": str(graph_path),
        "edge_id": edge_id,
        "flow": "control" if source["port"].get("type") == "CONTROL" else "data",
        "source": _indexed_port_summary(source),
        "target": _indexed_port_summary(target),
        "applied": apply,
    }
    if not apply:
        return result
    graph["edgeList"] = [
        item for item in graph.get("edgeList", []) if item.get("__uniqueId") != edge_id
    ]
    _remove_edge_ref(source["port"], edge_id)
    _remove_edge_ref(target["port"], edge_id)
    if backup:
        result["backup_path"] = _backup_graph(graph_path)
    _write_graph_document(graph_path, document)
    return result


def graph_edge_roundtrip_audit(
    baseline_dir: Path,
    current_dir: Path,
    edge_id: str,
    expected_target_port_id: str,
) -> dict:
    _, baseline_document = load_graph(baseline_dir)
    _, current_document = load_graph(current_dir)
    baseline_graph = baseline_document.get("containers", [{}])[0].get("graph", {})
    current_graph = current_document.get("containers", [{}])[0].get("graph", {})
    baseline_edge = _exact_edge(baseline_graph, edge_id)
    current_edge = _exact_edge(current_graph, edge_id)
    baseline_ports = _port_index(baseline_graph)
    current_ports = _port_index(current_graph)
    target = current_ports.get(current_edge.get("targetPortId"))
    refs = target["port"].get("refEdgeIds", []) if target else []
    baseline_summary = graph_summary(baseline_dir)
    current_summary = graph_summary(current_dir)
    return {
        "edge_id": edge_id,
        "baseline_target_port_id": baseline_edge.get("targetPortId"),
        "current_target_port_id": current_edge.get("targetPortId"),
        "expected_target_port_id": expected_target_port_id,
        "target_retained": current_edge.get("targetPortId") == expected_target_port_id,
        "target_reverse_reference_valid": edge_id in refs,
        "old_target_reference_removed": edge_id not in current_ports[
            baseline_edge.get("targetPortId")
        ]["port"].get("refEdgeIds", []),
        "structural_stable": all(
            baseline_summary[key] == current_summary[key]
            for key in ("node_count", "edge_count", "control_edge_count", "data_edge_count")
        ),
        "current_target": _indexed_port_summary(target) if target else None,
    }


def _exact_edge(graph: dict, edge_id: str) -> dict:
    edges = [edge for edge in graph.get("edgeList", []) if edge.get("__uniqueId") == edge_id]
    if len(edges) != 1:
        raise ValueError(f"Expected one exact edge ID {edge_id}; found {len(edges)}")
    return edges[0]


def _exact_node(graph: dict, node_id: str) -> dict:
    nodes = [node for node in graph.get("nodeList", []) if node.get("__uniqueId") == node_id]
    if len(nodes) != 1:
        raise ValueError(f"Expected one exact node ID {node_id}; found {len(nodes)}")
    return nodes[0]


def _refresh_object_ids(value, id_map: dict[str, str] | None = None) -> dict[str, str]:
    id_map = id_map or {}
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"__uniqueId", "_IdentityId"} and isinstance(item, str):
                id_map[item] = str(uuid.uuid4())
            else:
                _refresh_object_ids(item, id_map)
    elif isinstance(value, list):
        for item in value:
            _refresh_object_ids(item, id_map)
    for old_id, new_id in id_map.items():
        _replace_exact_value(value, old_id, new_id)
    return id_map


def _replace_exact_value(value, old_value: str, new_value: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if item == old_value:
                value[key] = new_value
            else:
                _replace_exact_value(item, old_value, new_value)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if item == old_value:
                value[index] = new_value
            else:
                _replace_exact_value(item, old_value, new_value)


def _replace_mapped_references(value, id_map: dict[str, str]) -> None:
    for old_id, new_id in id_map.items():
        _replace_exact_value(value, old_id, new_id)


def _disconnect_node(node: dict) -> None:
    for direction in ("inputPorts", "outputPorts"):
        for port in node.get(direction, []):
            port["refEdgeIds"] = []
            port["isConnected"] = False


def _offset_node(node: dict, offset_x: float, offset_y: float) -> None:
    for item in [node, *node.get("inputPorts", []), *node.get("outputPorts", [])]:
        position_key = "position" if item is node else "centerPosition"
        position = item.get(position_key)
        if isinstance(position, dict):
            position["x"] = position.get("x", 0) + offset_x
            position["y"] = position.get("y", 0) + offset_y


def _new_edge(
    graph: dict,
    edge_id: str,
    source_port_id: str,
    target_port_id: str,
    source: dict,
    target: dict,
) -> dict:
    owner_id = graph.get("__uniqueId")
    existing_edges = graph.get("edgeList", [])
    data_version = (
        existing_edges[0].get("_dataVersion")
        if existing_edges else {"primaryVersion": "8.1.0", "moduleVersion": []}
    )
    edge = {
        "__class": "Edge",
        "__uniqueId": edge_id,
        "_IdentityId": str(uuid.uuid4()),
        "_dataVersion": copy.deepcopy(data_version),
        "owner": {"__referenceId": owner_id},
        "type": "BEZIER",
        "sourcePortPosition": copy.deepcopy(source["port"].get("centerPosition", {"x": 0, "y": 0})),
        "targetPortPosition": copy.deepcopy(target["port"].get("centerPosition", {"x": 0, "y": 0})),
        "sourcePortId": source_port_id,
        "targetPortId": target_port_id,
        "isValid": True,
    }
    return edge


def _would_create_control_cycle(
    graph: dict, source_node_id: str, target_node_id: str, moving_edge_id: str,
) -> bool:
    ports = _port_index(graph)
    outgoing: dict[str, set[str]] = {}
    for edge in graph.get("edgeList", []):
        if edge.get("__uniqueId") == moving_edge_id:
            continue
        source = ports.get(edge.get("sourcePortId"))
        target = ports.get(edge.get("targetPortId"))
        if not source or not target or source["port"].get("type") != "CONTROL":
            continue
        outgoing.setdefault(source["node"].get("__uniqueId"), set()).add(
            target["node"].get("__uniqueId")
        )
    pending = [target_node_id]
    visited = set()
    while pending:
        node_id = pending.pop()
        if node_id == source_node_id:
            return True
        if node_id in visited:
            continue
        visited.add(node_id)
        pending.extend(outgoing.get(node_id, ()))
    return False


def _port_index(graph: dict) -> dict[str, dict]:
    return {
        port["__uniqueId"]: {"node": node, "port": port, "direction": direction}
        for node in graph.get("nodeList", [])
        for direction in ("inputPorts", "outputPorts")
        for port in node.get(direction, [])
    }


def _indexed_port_summary(indexed: dict) -> dict:
    return {
        "id": indexed["port"].get("__uniqueId"),
        "node_id": indexed["node"].get("__uniqueId"),
        "node": indexed["node"].get("name"),
        "port": indexed["port"].get("portName"),
        "type": indexed["port"].get("type"),
        "value_type": indexed["port"].get("valueTypeName"),
    }


def _remove_edge_ref(port: dict, edge_id: str) -> None:
    refs = [ref for ref in port.get("refEdgeIds", []) if ref != edge_id]
    port["refEdgeIds"] = refs
    port["isConnected"] = bool(refs)


def _add_edge_ref(port: dict, edge_id: str) -> None:
    refs = list(port.get("refEdgeIds", []))
    if edge_id not in refs:
        refs.append(edge_id)
    port["refEdgeIds"] = refs
    port["isConnected"] = True


def _write_graph_document(graph_path: Path, document: dict) -> None:
    payload = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=graph_path.parent, delete=False,
    ) as handle:
        handle.write(payload)
        temp_path = Path(handle.name)
    os.replace(temp_path, graph_path)


def _backup_graph(graph_path: Path) -> str:
    stamp = int(time.time() * 1000)
    backup_path = graph_path.with_name(f"graph.json.backup-{stamp}")
    shutil.copy2(graph_path, backup_path)
    return str(backup_path)


def _validate_literal_type(value_type: str | None, value) -> None:
    expected = {
        "Boolean": bool,
        "Bool": bool,
        "String": str,
        "Int": int,
        "Integer": int,
        "Float": (int, float),
        "Double": (int, float),
    }.get(value_type)
    if expected and (not isinstance(value, expected) or isinstance(value, bool) and expected is not bool):
        raise TypeError(f"Value is incompatible with Xiangsu port type {value_type}: {value!r}")


def graph_roundtrip_audit(
    baseline_dir: Path,
    current_dir: Path,
    node_id: str,
    port_name: str,
    preview_metadata: Path | None = None,
) -> dict:
    baseline_path, baseline_document = load_graph(baseline_dir)
    current_path, current_document = load_graph(current_dir)
    baseline_value = _exact_port_value(baseline_document, node_id, port_name)
    current_value = _exact_port_value(current_document, node_id, port_name)
    changes = _semantic_changes(baseline_document, current_document)
    baseline_summary = graph_summary(baseline_dir)
    current_summary = graph_summary(current_dir)
    target_changes = [
        change for change in changes
        if change["path"].endswith("/portValue/value")
        and change["before"] == baseline_value
        and change["after"] == current_value
    ]
    preview_occurrences = None
    if preview_metadata:
        preview_text = preview_metadata.read_text(encoding="utf-8")
        preview_occurrences = preview_text.count(
            json.dumps(current_value, ensure_ascii=False)[1:-1]
            if isinstance(current_value, str) else str(current_value)
        )
    return {
        "baseline_path": str(baseline_path),
        "current_path": str(current_path),
        "node_id": node_id,
        "port": port_name,
        "baseline_value": baseline_value,
        "current_value": current_value,
        "target_retained": baseline_value != current_value and bool(target_changes),
        "structural_stable": all(
            baseline_summary[key] == current_summary[key]
            for key in ("node_count", "edge_count", "control_edge_count", "data_edge_count")
        ),
        "baseline_structure": {
            key: baseline_summary[key]
            for key in ("node_count", "edge_count", "control_edge_count", "data_edge_count")
        },
        "current_structure": {
            key: current_summary[key]
            for key in ("node_count", "edge_count", "control_edge_count", "data_edge_count")
        },
        "semantic_change_count": len(changes),
        "normalization_change_count": len(changes) - len(target_changes),
        "changes": changes,
        "preview_metadata": str(preview_metadata) if preview_metadata else None,
        "preview_value_occurrences": preview_occurrences,
        "preview_confirmed": preview_occurrences is not None and preview_occurrences > 0,
    }


def _exact_port_value(document: dict, node_id: str, port_name: str):
    graph = document.get("containers", [{}])[0].get("graph", {})
    nodes = [node for node in graph.get("nodeList", []) if node.get("__uniqueId") == node_id]
    if len(nodes) != 1:
        raise ValueError(f"Expected one exact node ID {node_id}; found {len(nodes)}")
    ports = [
        port for direction in ("inputPorts", "outputPorts")
        for port in nodes[0].get(direction, [])
        if port.get("portName") == port_name
    ]
    if len(ports) != 1:
        raise ValueError(f"Expected one port named {port_name!r}; found {len(ports)}")
    return ports[0].get("portValue", {}).get("value")


def _semantic_changes(before, after, path: str = "") -> list[dict]:
    if type(before) is not type(after):
        return [{"path": path, "before": before, "after": after}]
    if isinstance(before, dict):
        changes = []
        for key in sorted(set(before) | set(after)):
            changes.extend(_semantic_changes(before.get(key), after.get(key), f"{path}/{key}"))
        return changes
    if isinstance(before, list):
        changes = []
        for index in range(max(len(before), len(after))):
            left = before[index] if index < len(before) else None
            right = after[index] if index < len(after) else None
            changes.extend(_semantic_changes(left, right, f"{path}/{index}"))
        return changes
    return [] if before == after else [{"path": path, "before": before, "after": after}]


def _port_detail(port: dict) -> dict:
    value = port.get("portValue")
    return {
        "id": port.get("__uniqueId"),
        "name": port.get("portName"),
        "type": port.get("type"),
        "value": value,
    }


def graph_edges(project_dir: Path, flow: str | None = None) -> list[dict]:
    _, graph = _main_graph(project_dir)
    ports: dict[str, dict] = {}
    for node in graph.get("nodeList", []):
        for direction in ("inputPorts", "outputPorts"):
            for port in node.get(direction, []):
                ports[port["__uniqueId"]] = {
                    "node_id": node.get("__uniqueId"),
                    "node": node.get("nodeName") or node.get("name"),
                    "port": port.get("portName"),
                    "port_type": port.get("type"),
                    "direction": direction,
                }
    results = []
    for edge in graph.get("edgeList", []):
        source = ports.get(edge.get("sourcePortId"), {})
        target = ports.get(edge.get("targetPortId"), {})
        edge_flow = "control" if source.get("port_type") == "CONTROL" else "data"
        if flow and flow != edge_flow:
            continue
        results.append({
            "id": edge.get("__uniqueId"),
            "valid": edge.get("isValid"),
            "flow": edge_flow,
            "source": source,
            "target": target,
        })
    return results


def graph_trace(project_dir: Path, query: str, flow: str = "control", depth: int = 8) -> dict:
    nodes = graph_nodes(project_dir)
    matches = [
        node for node in nodes
        if query.casefold() in str(node["id"]).casefold()
        or query.casefold() in str(node["name"]).casefold()
    ]
    if not matches:
        raise ValueError(f"No graph node matched: {query}")
    edges = graph_edges(project_dir, flow)
    outgoing: dict[str, list[dict]] = {}
    for edge in edges:
        outgoing.setdefault(edge["source"].get("node_id"), []).append(edge)
    paths = []

    def walk(node_id: str, path: list[dict], visited: set[str]) -> None:
        next_edges = outgoing.get(node_id, [])
        if len(path) >= depth or not next_edges:
            paths.append(path)
            return
        for edge in next_edges:
            target_id = edge["target"].get("node_id")
            step = {
                "source": edge["source"].get("node"),
                "source_port": edge["source"].get("port"),
                "target": edge["target"].get("node"),
                "target_port": edge["target"].get("port"),
            }
            if not target_id or target_id in visited:
                paths.append(path + [step])
                continue
            walk(target_id, path + [step], visited | {target_id})

    for match in matches:
        walk(match["id"], [], {match["id"]})
    return {"query": query, "flow": flow, "depth": depth, "matches": matches, "paths": paths}


def graph_summary(project_dir: Path) -> dict:
    graph_path, graph = _main_graph(project_dir)
    nodes = graph_nodes(project_dir)
    edges = graph_edges(project_dir)
    variables = graph.get("variableList", [])
    return {
        "path": str(graph_path),
        "panel_name": graph.get("panelName"),
        "graph_type": graph.get("graphType"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "control_edge_count": sum(edge["flow"] == "control" for edge in edges),
        "data_edge_count": sum(edge["flow"] == "data" for edge in edges),
        "variable_count": len(variables),
        "node_classes": dict(Counter(node["class"] for node in nodes)),
        "categories": dict(Counter(node["category"] or "Uncategorized" for node in nodes)),
        "error_nodes": [node for node in nodes if node["error"]],
    }


def gameplay_summary(project_dir: Path) -> dict:
    _, graph = _main_graph(project_dir)
    nodes = graph.get("nodeList", [])
    names = Counter(node.get("name") for node in nodes)
    variables = graph.get("variableList", [])
    declared_variable_names = [
        variable.get("name") or variable.get("variableName")
        for variable in variables
    ]
    variable_names = sorted({
        node.get("name") for node in nodes
        if node.get("__class") == "VariableNode" and node.get("name")
    })
    if any(declared_variable_names):
        variable_names = sorted(name for name in declared_variable_names if name)
    comments = [
        node.get("name") for node in nodes
        if node.get("__class") == "CommentNode"
    ]
    groups = [
        node.get("name") for node in nodes
        if node.get("__class") in {"Group", "TemplateGroup"}
    ]
    return {
        "events": {
            name: names[name] for name in (
                "Start", "Update", "Finger Touch", "Video Record",
                "Collision Event 2D", "Timer",
            ) if names[name]
        },
        "physics": {
            name: names[name] for name in (
                "Collision Event 2D", "Ray Cast 2D", "Ray Hit Info 2D",
            ) if names[name]
        },
        "control": {
            name: names[name] for name in (
                "Gate", "If", "Sequence", "Do Once", "For Loop",
            ) if names[name]
        },
        "variables": variable_names,
        "subgraphs": groups,
        "comments": comments,
        "capabilities": {
            "recording_starts_game": bool(names["Video Record"]),
            "touch_input": bool(names["Finger Touch"]),
            "per_frame_update": bool(names["Update"]),
            "collision_scoring_possible": bool(names["Collision Event 2D"]),
            "raycast_aiming": bool(names["Ray Cast 2D"] and names["Ray Hit Info 2D"]),
            "timed_gameplay": bool(names["Timer"]),
            "state_machine": any("状态" in (name or "") for name in variable_names),
        },
    }

