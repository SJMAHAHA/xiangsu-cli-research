# xiangsu-cli-research

An independent, unofficial research CLI for inspecting and cautiously modifying
project files created by Xiangsu (像塑).

The public edition operates offline on project directories supplied by the
user. It does not bundle Xiangsu, official projects, proprietary assets,
generated application code, credentials, runtime bridge plugins, or internal
SDK discovery tools.

## Research Goal

The long-term goal is to explore whether AI agents and other automation tools
can turn a natural-language prompt into a batch of editable Douyin effect
projects.

For example, an automation workflow could receive a prompt describing a face
effect, identify the required components and parameters, create or modify the
corresponding visual graph, validate the project, and prepare multiple variants
for human review. The intended role of automation is to accelerate repetitive
authoring work while keeping creators responsible for final inspection,
testing, rights clearance, and publication.

This repository is an early interoperability study rather than a complete
prompt-to-effect production system.

## Research Results

The research produced a usable offline toolkit and clarified where reliable
automation is currently possible.

### Working Or Substantially Working

- Discovering, inspecting, validating, backing up, and comparing project files.
- Reading visual-graph nodes, ports, edges, variables, and component properties.
- Applying narrowly scoped graph and property changes with backup and dry-run
  safeguards.
- Modifying many existing face-effect parameters, including makeup, face
  shaping, beauty, and related component settings.
- Building repeatable checks for whether a project-file mutation was preserved.

Existing face effects can therefore be inspected and modified with reasonable
reliability, although every result still requires editor and device testing.

### Not Yet Successful

- Reliably generating a complete interactive mini-game from a prompt.
- Reproducing complex visual-programming behavior across editor preview and
  mobile runtime.
- Fully automating gameplay state, physics, scoring, repeated attempts, and
  settlement behavior without manual correction.

An experimental football mini-game reached the project-file and graph-editing
stage, but its runtime behavior remained inconsistent. It is treated as an
unsuccessful prototype and a source of engineering lessons, not as a supported
feature.

Overall, the study suggests that parameter-oriented face effects are a
practical near-term automation target. Complex interactive effects require
deeper behavioral verification and more reliable authoring interfaces before
prompt-driven batch production can be considered dependable.

## Scope

- Inspect, validate, back up, and compare user-owned project directories.
- Summarize entities, components, visual-graph nodes, ports, edges, and flows.
- Apply narrowly scoped graph edits with dry-run and backup defaults.
- Document observations and failure modes from interoperability research.

## Installation

```bash
cd agent-harness
python -m venv .venv
. .venv/bin/activate
pip install -e .[dev]
cli-anything-xiangsu --help
```

## Examples

```bash
cli-anything-xiangsu --json project validate /path/to/your/project
cli-anything-xiangsu --json project diff before after
cli-anything-xiangsu --json graph summary /path/to/your/project
cli-anything-xiangsu --json graph trace /path/to/your/project "Video Record"
cli-anything-xiangsu --json graph set-port /path/to/your/project NODE PORT 0.8
```

Graph mutations default to dry-run where supported. Use `--apply` only on a
backup of a project you own or are authorized to modify.

## Relationship to CLI-Anything

This project was independently developed using the harness methodology and
project structure inspired by [HKUDS/CLI-Anything](https://github.com/HKUDS/CLI-Anything).
It is not an official CLI-Anything project and is not endorsed by HKUDS.

CLI-Anything is licensed under Apache-2.0. This project also uses Apache-2.0;
see [NOTICE](NOTICE) and [LICENSE](LICENSE).

## Legal And Ethical Notice

This is an independent educational and interoperability research project. It is
not affiliated with, authorized by, or endorsed by ByteDance, Douyin, Xiangsu,
or HKUDS. Product names are used only to identify compatibility targets.

Use this software only with projects and data you own or are authorized to
inspect. You are responsible for complying with applicable law, licenses, and
platform terms. See [LEGAL.md](LEGAL.md) before use.

## Public-Release Exclusions

The repository intentionally excludes:

- Official or third-party effect projects and media assets.
- Application binaries, SDK files, caches, logs, and account information.
- Generated application code and mobile-preview packages.
- Runtime bridge plugins and internal SDK discovery experiments.
- Project-specific recipes derived from official examples.

## License

Apache License 2.0. No application or approval is required to use this license:
copyright exists automatically, and the license text states the permissions
granted by contributors.
