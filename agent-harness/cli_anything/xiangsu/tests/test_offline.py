import json
from pathlib import Path

from cli_anything.xiangsu.core.effects import property_nodes, set_property_node
from cli_anything.xiangsu.core.graphs import graph_edges, graph_summary, graph_trace
from cli_anything.xiangsu.core.instances import read_instances, search_instances
from cli_anything.xiangsu.core.projects import copy_project, project_diff, validate_project


def make_project(root: Path) -> Path:
    project = root / "demo"
    (project / "Assets").mkdir(parents=True)
    (project / "Graph").mkdir()
    (project / "effect.dyehpj").write_text(
        json.dumps({"name": "synthetic-demo", "version": "1.0", "projectID": "synthetic"}),
        encoding="utf-8",
    )
    (project / "Assets/main.scene").write_text("%YAML 1.1\n", encoding="utf-8")
    start = {
        "__class": "ScriptTemplateNode", "__uniqueId": "start", "name": "Start",
        "category": "Event", "inputPorts": [], "outputPorts": [{
            "__uniqueId": "out", "portName": "Next", "type": "CONTROL",
            "isConnected": True, "refEdgeIds": ["edge"],
        }],
    }
    setter = {
        "__class": "PropertyNode", "__uniqueId": "setter", "name": "Synthetic Setter",
        "category": "Component Property", "accessType": "SETTER", "extraType": "Synthetic",
        "property": "strength", "inputPorts": [{
            "__uniqueId": "in", "portName": "Enter", "type": "CONTROL",
            "isConnected": True, "refEdgeIds": ["edge"],
        }, {
            "__uniqueId": "value", "portName": "Value", "type": "DATA",
            "portValue": {"type": "Number", "value": 0.5},
        }], "outputPorts": [],
    }
    (project / "Graph/graph.json").write_text(json.dumps({
        "containers": [{"graph": {
            "panelName": "Synthetic", "graphType": "SCRIPT",
            "nodeList": [start, setter],
            "edgeList": [{"__uniqueId": "edge", "sourcePortId": "out", "targetPortId": "in"}],
            "variableList": [],
        }}],
    }), encoding="utf-8")
    return project


def test_project_validation_copy_and_diff(tmp_path):
    project = make_project(tmp_path)
    assert validate_project(project)["valid"]
    snapshot = tmp_path / "snapshot"
    copy_project(project, snapshot)
    (snapshot / "Assets/main.scene").write_text("changed", encoding="utf-8")
    assert project_diff(project, snapshot)["changed"][0]["path"] == "Assets/main.scene"


def test_effect_property_read_and_write(tmp_path):
    project = make_project(tmp_path)
    assert property_nodes(project)[0]["value"]["value"] == 0.5
    set_property_node(project, "setter", 0.8)
    assert property_nodes(project)[0]["value"]["value"] == 0.8


def test_graph_summary_edges_and_trace(tmp_path):
    project = make_project(tmp_path)
    assert graph_summary(project)["control_edge_count"] == 1
    assert graph_edges(project)[0]["source"]["node"] == "Start"
    assert graph_trace(project, "Start")["paths"][0][0]["target"] == "Synthetic Setter"


def test_synthetic_instance_export(tmp_path):
    export = tmp_path / "export/effect"
    export.mkdir(parents=True)
    (export / "scene.json").write_text(json.dumps({
        "version": "1", "entities": [{
            "name": "Root", "components": [{"extraType": "SyntheticComponent"}], "children": [],
        }],
    }), encoding="utf-8")
    index = read_instances(export.parent)
    assert index["component_types"] == {"SyntheticComponent": 1}
    assert search_instances(index, "SyntheticComponent")
