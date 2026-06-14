from __future__ import annotations

import json
from pathlib import Path

import click

from . import __version__
from .core.effects import parse_json_value, property_nodes, set_property_node
from .core.graphs import (
    clone_graph_node,
    connect_graph_ports,
    delete_graph_node,
    disconnect_graph_edge,
    gameplay_summary,
    graph_edge_roundtrip_audit,
    graph_edges,
    graph_node_details,
    graph_nodes,
    graph_ports,
    graph_roundtrip_audit,
    graph_summary,
    graph_trace,
    rewire_graph_edge_target,
    set_graph_port_value,
)
from .core.instances import read_instances, search_instances
from .core.projects import (
    copy_project,
    default_backup_path,
    discover_projects,
    inspect_project,
    project_diff,
    resolve_project,
    validate_project,
)


def emit(data, json_mode: bool) -> None:
    if json_mode:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))
    elif isinstance(data, dict):
        for key, value in data.items():
            click.echo(f"{key}: {value}")
    elif isinstance(data, list):
        for item in data:
            click.echo(item)
    else:
        click.echo(data)


@click.group(invoke_without_command=True)
@click.version_option(__version__)
@click.option("--json", "json_mode", is_flag=True, help="Emit machine-readable JSON")
@click.option("--support-dir", type=click.Path(path_type=Path), default=Path.cwd(), hidden=True)
@click.pass_context
def cli(ctx: click.Context, json_mode: bool, support_dir: Path) -> None:
    """Offline research CLI for user-owned Xiangsu project files."""
    ctx.ensure_object(dict)
    ctx.obj.update(json=json_mode, support_dir=support_dir)
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@cli.group()
def project() -> None:
    """Discover, inspect, validate, copy, and compare project directories."""


@project.command("list")
@click.pass_context
def project_list(ctx: click.Context) -> None:
    emit(discover_projects(ctx.obj["support_dir"]), ctx.obj["json"])


@project.command("inspect")
@click.argument("project_value", required=False)
@click.pass_context
def project_inspect(ctx: click.Context, project_value: str | None) -> None:
    emit(inspect_project(resolve_project(ctx.obj["support_dir"], project_value)), ctx.obj["json"])


@project.command("validate")
@click.argument("project_value", required=False)
@click.pass_context
def project_validate(ctx: click.Context, project_value: str | None) -> None:
    result = validate_project(resolve_project(ctx.obj["support_dir"], project_value))
    emit(result, ctx.obj["json"])
    if not result["valid"]:
        raise click.exceptions.Exit(2)


@project.command("backup")
@click.argument("project_value", required=False)
@click.option("--output", "-o", type=click.Path(path_type=Path))
@click.pass_context
def project_backup(ctx: click.Context, project_value: str | None, output: Path | None) -> None:
    source = resolve_project(ctx.obj["support_dir"], project_value)
    emit(copy_project(source, output or default_backup_path(source, Path.cwd() / "backups")), ctx.obj["json"])


@project.command("diff")
@click.argument("left", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.argument("right", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.pass_context
def project_diff_command(ctx: click.Context, left: Path, right: Path) -> None:
    emit(project_diff(left.resolve(), right.resolve()), ctx.obj["json"])


@cli.group()
def effects() -> None:
    """Inspect and update existing graph-exposed property nodes."""


@effects.command("list")
@click.argument("project_value")
@click.pass_context
def effects_list(ctx: click.Context, project_value: str) -> None:
    emit(property_nodes(resolve_project(ctx.obj["support_dir"], project_value)), ctx.obj["json"])


@effects.command("set")
@click.argument("project_value")
@click.argument("node_id")
@click.argument("value")
@click.option("--no-backup", is_flag=True)
@click.pass_context
def effects_set(ctx: click.Context, project_value: str, node_id: str, value: str, no_backup: bool) -> None:
    project_dir = resolve_project(ctx.obj["support_dir"], project_value)
    emit(set_property_node(project_dir, node_id, parse_json_value(value), not no_backup), ctx.obj["json"])


@cli.group()
def graph() -> None:
    """Inspect and cautiously modify a project's visual graph."""


@graph.command("summary")
@click.argument("project_value")
@click.pass_context
def graph_summary_command(ctx: click.Context, project_value: str) -> None:
    emit(graph_summary(resolve_project(ctx.obj["support_dir"], project_value)), ctx.obj["json"])


@graph.command("nodes")
@click.argument("project_value")
@click.option("--query")
@click.pass_context
def graph_nodes_command(ctx: click.Context, project_value: str, query: str | None) -> None:
    emit(graph_nodes(resolve_project(ctx.obj["support_dir"], project_value), query), ctx.obj["json"])


@graph.command("detail")
@click.argument("project_value")
@click.argument("query")
@click.pass_context
def graph_detail_command(ctx: click.Context, project_value: str, query: str) -> None:
    emit(graph_node_details(resolve_project(ctx.obj["support_dir"], project_value), query), ctx.obj["json"])


@graph.command("ports")
@click.argument("project_value")
@click.option("--flow", type=click.Choice(["control", "data"]))
@click.option("--direction", type=click.Choice(["inputPorts", "outputPorts"]))
@click.option("--unconnected", is_flag=True)
@click.pass_context
def graph_ports_command(ctx, project_value, flow, direction, unconnected) -> None:
    emit(graph_ports(resolve_project(ctx.obj["support_dir"], project_value), flow, direction, unconnected), ctx.obj["json"])


@graph.command("edges")
@click.argument("project_value")
@click.option("--flow", type=click.Choice(["control", "data"]))
@click.pass_context
def graph_edges_command(ctx: click.Context, project_value: str, flow: str | None) -> None:
    emit(graph_edges(resolve_project(ctx.obj["support_dir"], project_value), flow), ctx.obj["json"])


@graph.command("trace")
@click.argument("project_value")
@click.argument("query")
@click.option("--flow", type=click.Choice(["control", "data"]), default="control")
@click.option("--depth", type=click.IntRange(1, 30), default=8)
@click.pass_context
def graph_trace_command(ctx, project_value, query, flow, depth) -> None:
    emit(graph_trace(resolve_project(ctx.obj["support_dir"], project_value), query, flow, depth), ctx.obj["json"])


@graph.command("gameplay")
@click.argument("project_value")
@click.pass_context
def graph_gameplay_command(ctx: click.Context, project_value: str) -> None:
    emit(gameplay_summary(resolve_project(ctx.obj["support_dir"], project_value)), ctx.obj["json"])


def _mutation_options(function):
    function = click.option("--no-backup", is_flag=True)(function)
    return click.option("--apply", is_flag=True, help="Write the change; default is dry-run")(function)


@graph.command("set-port")
@click.argument("project_value")
@click.argument("node_query")
@click.argument("port_name")
@click.argument("value")
@_mutation_options
@click.pass_context
def graph_set_port_command(ctx, project_value, node_query, port_name, value, apply, no_backup) -> None:
    result = set_graph_port_value(
        resolve_project(ctx.obj["support_dir"], project_value),
        node_query, port_name, parse_json_value(value), apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("rewire-target")
@click.argument("project_value")
@click.argument("edge_id")
@click.argument("target_port_id")
@_mutation_options
@click.pass_context
def graph_rewire_command(ctx, project_value, edge_id, target_port_id, apply, no_backup) -> None:
    result = rewire_graph_edge_target(
        resolve_project(ctx.obj["support_dir"], project_value),
        edge_id, target_port_id, apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("clone-node")
@click.argument("project_value")
@click.argument("node_id")
@click.option("--name")
@_mutation_options
@click.pass_context
def graph_clone_command(ctx, project_value, node_id, name, apply, no_backup) -> None:
    result = clone_graph_node(
        resolve_project(ctx.obj["support_dir"], project_value),
        node_id, name, 260, 180, apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("connect")
@click.argument("project_value")
@click.argument("source_port_id")
@click.argument("target_port_id")
@_mutation_options
@click.pass_context
def graph_connect_command(ctx, project_value, source_port_id, target_port_id, apply, no_backup) -> None:
    result = connect_graph_ports(
        resolve_project(ctx.obj["support_dir"], project_value),
        source_port_id, target_port_id, apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("disconnect")
@click.argument("project_value")
@click.argument("edge_id")
@_mutation_options
@click.pass_context
def graph_disconnect_command(ctx, project_value, edge_id, apply, no_backup) -> None:
    result = disconnect_graph_edge(
        resolve_project(ctx.obj["support_dir"], project_value),
        edge_id, apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("delete-node")
@click.argument("project_value")
@click.argument("node_id")
@_mutation_options
@click.pass_context
def graph_delete_command(ctx, project_value, node_id, apply, no_backup) -> None:
    result = delete_graph_node(
        resolve_project(ctx.obj["support_dir"], project_value),
        node_id, apply, not no_backup,
    )
    emit(result, ctx.obj["json"])


@graph.command("roundtrip")
@click.argument("baseline_project")
@click.argument("current_project")
@click.argument("node_id")
@click.argument("port_name")
@click.pass_context
def graph_roundtrip_command(ctx, baseline_project, current_project, node_id, port_name) -> None:
    result = graph_roundtrip_audit(
        resolve_project(ctx.obj["support_dir"], baseline_project),
        resolve_project(ctx.obj["support_dir"], current_project),
        node_id, port_name, None,
    )
    emit(result, ctx.obj["json"])


@graph.command("edge-roundtrip")
@click.argument("baseline_project")
@click.argument("current_project")
@click.argument("edge_id")
@click.argument("expected_target_port_id")
@click.pass_context
def graph_edge_roundtrip_command(ctx, baseline_project, current_project, edge_id, expected_target_port_id) -> None:
    result = graph_edge_roundtrip_audit(
        resolve_project(ctx.obj["support_dir"], baseline_project),
        resolve_project(ctx.obj["support_dir"], current_project),
        edge_id, expected_target_port_id,
    )
    emit(result, ctx.obj["json"])


@cli.group()
def instances() -> None:
    """Inspect entity and component summaries from a user-provided scene export."""


@instances.command("list")
@click.argument("path", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.pass_context
def instances_list(ctx: click.Context, path: Path) -> None:
    emit(read_instances(path.resolve()), ctx.obj["json"])


@instances.command("search")
@click.argument("path", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.argument("query")
@click.pass_context
def instances_search(ctx: click.Context, path: Path, query: str) -> None:
    emit(search_instances(read_instances(path.resolve()), query), ctx.obj["json"])
