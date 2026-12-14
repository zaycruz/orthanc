#!/usr/bin/env python3
"""Generate Orthanc website documentation and agent-discovery artifacts.

Generates from an offline ``orthanc`` binary (using an isolated temporary HOME
and ``ORTHANC_IGNORE_CONFIG=1``):
  - docs/agent-manifest.json
  - docs/llms.txt
  - docs/llms-full.txt
  - docs/docs/index.html
  - docs/sitemap.xml

Usage:
  python3 scripts/generate_docs.py --bin /path/to/orthanc
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


NAV_HTML = (
    '<nav class="nav" aria-label="Primary">'
    '<a href="/#demo">Demo</a>'
    '<a href="/#install">Install</a>'
    '<a href="/vs/">Compare</a>'
    '<a href="/docs/" aria-current="page">Docs</a>'
    '<a href="/changelog/">Changelog</a>'
    '<a href="/security/">Security</a>'
    '<a href="https://github.com/zaycruz/orthanc">GitHub</a>'
    "</nav>"
)

FOOTER_HTML = (
    '<footer><div class="wrap">'
    "<p>Orthanc is proprietary software distributed as compiled binaries under the "
    '<a href="https://github.com/zaycruz/orthanc/blob/main/LICENSE" rel="noopener">license</a> '
    "in each archive. Palantir and Foundry are trademarks of Palantir Technologies Inc. Not affiliated.</p>"
    '<nav aria-label="Footer">'
    '<a href="/vs/">Compare</a>'
    '<a href="/docs/">Docs</a>'
    '<a href="/security/">Security</a>'
    '<a href="https://github.com/zaycruz/orthanc" rel="noopener">GitHub</a>'
    '<a href="https://github.com/zaycruz/orthanc/releases" rel="noopener">Releases</a>'
    '<a href="https://github.com/zaycruz/orthanc/issues" rel="noopener">Issues</a>'
    "</nav>"
    "</div></footer>"
)


def run_offline(bin_path: str, args: list[str], home_dir: str) -> str:
    """Run the orthanc binary offline with an isolated empty HOME."""
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": home_dir,
        "XDG_CONFIG_HOME": os.path.join(home_dir, ".config"),
        "ORTHANC_IGNORE_CONFIG": "1",
    }
    proc = subprocess.run(
        [bin_path, *args],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def parse_root_help_descriptions(help_text: str) -> dict[str, str]:
    """Extract top-level command descriptions from ``orthanc --help``."""
    descriptions: dict[str, str] = {}
    in_commands = False
    for line in help_text.splitlines():
        if line.strip() == "Commands:":
            in_commands = True
            continue
        if in_commands:
            if not line.strip():
                break
            if not line.startswith("  "):
                break
            match = re.match(r"^\s{2}([a-z0-9-]+)\s{2,}(.+)$", line)
            if match:
                name, desc = match.group(1), match.group(2).strip()
                if name != "help":
                    descriptions[name] = desc
    return descriptions


def count_e2e_cases(e2e_dir: Path) -> int:
    """Count total test cases across ``e2e/cases/*.json``."""
    total = 0
    for path in sorted(e2e_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            total += len(payload)
        elif isinstance(payload, dict) and isinstance(payload.get("cases"), list):
            total += len(payload["cases"])
        else:
            total += 1
    return total


def approval_summary(cmd: dict) -> str:
    """Describe approval and confirmation requirements for a command."""
    parts: list[str] = []
    args = cmd.get("args", [])
    flag_names = {a.get("flag") for a in args if a.get("flag")}
    if cmd.get("kind") == "mutation" and "--apply" in flag_names:
        parts.append("--apply")
    if "--yes" in flag_names:
        parts.append("--yes")
    if "operator_approval" in cmd:
        scope = cmd.get("operator_approval_scope", "always")
        parts.append(f"operator_approval ({scope})")
    return ", ".join(parts)


def format_arg_spec(arg: dict) -> str:
    """Render a compact argument signature for markdown and HTML."""
    kind = arg.get("kind")
    if kind == "positional":
        name = arg.get("name", "arg")
        base = f"<{name}>" if arg.get("required") else f"[{name}]"
        return f"{base}..." if arg.get("repeatable") else base
    flag = arg.get("flag") or f"--{arg.get('name', '')}"
    if arg.get("takes_value"):
        val_name = arg.get("name", "value").upper()
        return f"{flag} <{val_name}>"
    return flag


def group_commands(manifest_data: dict, root_descs: dict[str, str]) -> list[dict]:
    """Organize manifest commands into ordered top-level groups."""
    groups_by_path = {g["path"]: g for g in manifest_data.get("groups", [])}
    cmds_by_top: dict[str, list[dict]] = defaultdict(list)
    order: list[str] = []

    for cmd in manifest_data.get("commands", []):
        top = cmd["path"].split()[0]
        if top not in cmds_by_top:
            order.append(top)
        cmds_by_top[top].append(cmd)

    # Preserve root --help command ordering where available, appending any extras.
    ordered_tops = [t for t in root_descs if t in cmds_by_top]
    for top in order:
        if top not in ordered_tops:
            ordered_tops.append(top)

    result = []
    for top in ordered_tops:
        cmds = cmds_by_top[top]
        group_meta = groups_by_path.get(top, {})
        desc = group_meta.get("description") or root_descs.get(top) or cmds[0].get("description", "")
        result.append(
            {
                "name": top,
                "description": desc,
                "how_it_works": group_meta.get("how_it_works", ""),
                "example": group_meta.get("example", ""),
                "commands": cmds,
            }
        )
    return result


def build_llms_txt(version_tag: str, site_url: str, groups: list[dict], manifest_data: dict) -> str:
    """Build concise llmstxt.org-compliant index at /llms.txt."""
    cmds = manifest_data["commands"]
    reads = sum(1 for c in cmds if c.get("kind") == "read-only")
    mutations = sum(1 for c in cmds if c.get("kind") == "mutation")
    locals_ = sum(1 for c in cmds if c.get("kind") == "local")

    lines = [
        "# Orthanc",
        "",
        (
            f"> Agent-native Rust CLI for Palantir Foundry ({version_tag}). "
            f"{len(cmds)} commands ({reads} read-only, {mutations} plan-first mutations, {locals_} local). "
            "Every command supports `--agent` for a unified `foundry-agent-v1` JSON envelope, "
            "and writes print an HTTP/GraphQL plan until `--apply` is passed."
        ),
        "",
        "## Quickstart & Contract",
        "",
        f"- Install: `curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | sh`",
        f"- Pinned ({version_tag}): `curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | ORTHANC_VERSION={version_tag} sh`",
        "- Agent mode: pass `--agent` on any command for a single `foundry-agent-v1` JSON object (`schema_version`, `data`, `meta`, `warnings`, `errors`, `pagination`, `artifacts`).",
        "- Write safety: mutations emit a plan by default and send nothing until `--apply` is passed. Permanent writes and `--agent` applies also require `--yes`; high-risk governance writes carry `operator_approval`.",
        "- Read-only profiles: `orthanc configure profile set PROFILE --read-only` blocks every write before credentials load.",
        "",
        "## Machine-Readable & Human Docs",
        "",
        f"- [Full LLM Reference]({site_url}/llms-full.txt): Complete self-contained Markdown reference for all {len(cmds)} commands, flags, envelope contract, and safety rules.",
        f"- [Agent Command Manifest]({site_url}/agent-manifest.json): Raw `orthanc --agent agent-manifest` JSON schema ({len(cmds)} commands, args, auth, approval gates).",
        f"- [Interactive Documentation]({site_url}/docs/): Searchable HTML reference grouped by Foundry resource.",
        f"- [Orthanc vs Palantir MCP & pltr-cli]({site_url}/vs/): Empirical latency, token, safety, and feature comparison.",
        f"- [Compare & FAQ]({site_url}/compare/): Orthanc vs Palantir MCP, Ontology MCP, the Foundry Platform SDK and OSDK, and pltr-cli, plus answers on licensing, data flow, platforms and trying it without Foundry.",
        f"- [Security & Credentials]({site_url}/security/): Token storage (macOS Keychain, Linux Secret Service, 0600 file fallback), hosts contacted, and install verification.",
        f"- [Changelog]({site_url}/changelog/): Release history and breaking changes.",
        "- [claude-foundry](https://github.com/zaycruz/claude-foundry): MIT plugin that lets Claude Code work in Foundry through Orthanc (install Orthanc separately).",
        "- [orthanc-cursor](https://github.com/zaycruz/orthanc-cursor): MIT plugin that lets Grok Bots and Cursor agents work in Foundry through Orthanc (install Orthanc separately).",
        "",
        "## Command Groups",
        "",
    ]

    for grp in groups:
        name = grp["name"]
        count = len(grp["commands"])
        unit = "command" if count == 1 else "commands"
        desc = grp["description"].rstrip(".")
        lines.append(f"- [`{name}`]({site_url}/docs/#group-{name}): {desc} ({count} {unit}).")

    lines.append("")
    return "\n".join(lines)


def build_llms_full_txt(
    version_tag: str,
    version_num: str,
    site_url: str,
    groups: list[dict],
    manifest_data: dict,
) -> str:
    """Build complete self-contained Markdown documentation at /llms-full.txt."""
    cmds = manifest_data["commands"]
    contract = manifest_data.get("contract", {})
    env_vars = manifest_data.get("environment", [])
    reads = sum(1 for c in cmds if c.get("kind") == "read-only")
    mutations = sum(1 for c in cmds if c.get("kind") == "mutation")
    locals_ = sum(1 for c in cmds if c.get("kind") == "local")

    lines = [
        f"# Orthanc {version_tag} — Complete Reference",
        "",
        (
            f"Orthanc (`orthanc {version_num}`) is a compiled Rust CLI for Palantir Foundry "
            f"with {len(cmds)} commands ({reads} read-only, {mutations} mutations, {locals_} local) "
            f"across {len(groups)} top-level command groups."
        ),
        "",
        f"- Website: {site_url}/",
        f"- Docs: {site_url}/docs/",
        f"- Concise index: {site_url}/llms.txt",
        f"- Machine-readable manifest: {site_url}/agent-manifest.json",
        "",
        "## Installation",
        "",
        "```bash",
        "curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | sh",
        'export PATH="$HOME/.local/bin:$PATH"',
        "orthanc --version",
        "```",
        "",
        f"Pinned install (`{version_tag}`):",
        "",
        "```bash",
        "curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | \\",
        f"  ORTHANC_VERSION={version_tag} sh",
        "```",
        "",
        "First-run setup:",
        "",
        "```bash",
        "orthanc onboarding",
        "orthanc verify",
        "```",
        "",
        "Supported targets: macOS Apple Silicon (`aarch64-apple-darwin`), macOS Intel (`x86_64-apple-darwin`), Linux x86_64 (`x86_64-unknown-linux-gnu`, glibc >= 2.35).",
        "",
        "## Agent Envelope (`--agent`, `foundry-agent-v1`)",
        "",
        "Pass `--agent` on any command (including argument/parse errors) to emit one JSON object:",
        "",
        "```json",
        "{",
        '  "schema_version": "foundry-agent-v1",',
        '  "data": {},',
        '  "meta": {},',
        '  "warnings": [],',
        '  "errors": [],',
        '  "pagination": null,',
        '  "artifacts": []',
        "}",
        "```",
        "",
        "### Exit Codes",
        "",
    ]

    for label, code in sorted(contract.get("exit_codes", {}).items(), key=lambda kv: kv[1]):
        lines.append(f"- `{code}`: `{label}`")

    lines.extend(["", "### Error Types", ""])
    for etype in contract.get("error_types", []):
        lines.append(f"- `{etype}`")

    lines.extend(["", "### Warning Codes", ""])
    for wcode in contract.get("warning_codes", []):
        lines.append(f"- `{wcode}`")

    lines.extend(["", "### Environment Variables", ""])
    for evar in env_vars:
        lines.append(f"- `{evar}`")

    lines.extend(
        [
            "",
            "## Plan-First Safety & Operator Approval",
            "",
            "- **Read-only (`read-only`)**: Queries Foundry without changing state.",
            "- **Local (`local`)**: Runs on the local machine without calling Foundry.",
            "- **Mutation (`mutation`)**: Prints the exact request plan by default and changes nothing until `--apply` is passed.",
            "- **Confirmation (`--yes`)**: Required under `--agent` for guarded mutations, and in every mode for permanent writes whose plan reports `permanent`.",
            "- **Operator approval (`operator_approval`)**: High-impact governance or main-branch writes carry `operator_approval` and `operator_approval_scope` (`always` or branch-scoped) in `agent-manifest.json`.",
            "- **Read-only profiles**: `orthanc configure profile set PROFILE --read-only` refuses all mutations before loading credentials.",
            "",
            "## Command Reference",
            "",
        ]
    )

    for grp in groups:
        unit = "command" if len(grp["commands"]) == 1 else "commands"
        lines.append(f"### `{grp['name']}` ({len(grp['commands'])} {unit})")
        lines.append("")
        if grp["description"]:
            lines.append(grp["description"])
            lines.append("")
        if grp["how_it_works"]:
            lines.append(f"**How it works:** {grp['how_it_works']}")
            lines.append("")
        if grp["example"]:
            lines.append("```bash")
            lines.append(grp["example"])
            lines.append("```")
            lines.append("")

        for cmd in grp["commands"]:
            path = cmd["path"]
            kind = cmd.get("kind", "")
            auth = cmd.get("auth", "local")
            hidden_tag = " [hidden]" if cmd.get("hidden") else ""
            approval = approval_summary(cmd)
            meta_bits = [f"kind: `{kind}`", f"auth: `{auth}`"]
            if approval:
                meta_bits.append(f"gates: `{approval}`")
            lines.append(f"#### `orthanc {path}`{hidden_tag}")
            lines.append("")
            lines.append(f"- {' · '.join(meta_bits)}")
            if cmd.get("description"):
                lines.append(f"- {cmd['description']}")
            if cmd.get("effect"):
                lines.append(f"- Effect: {cmd['effect']}")
            if cmd.get("failure_state"):
                lines.append(f"- Failure state: {cmd['failure_state']}")
            if cmd.get("example"):
                lines.append(f"- Example: `{cmd['example']}`")
            args = cmd.get("args", [])
            if args:
                lines.append("- Arguments & flags:")
                for arg in args:
                    sig = format_arg_spec(arg)
                    details = []
                    if arg.get("required"):
                        details.append("required")
                    if arg.get("default") is not None:
                        details.append(f"default: `{arg['default']}`")
                    if arg.get("values"):
                        details.append("values: " + ", ".join(f"`{v}`" for v in arg["values"]))
                    if arg.get("hidden"):
                        details.append("hidden")
                    suffix = f" ({'; '.join(details)})" if details else ""
                    help_text = (arg.get("help") or "").strip()
                    lines.append(f"  - `{sig}`{suffix}: {help_text}" if help_text else f"  - `{sig}`{suffix}")
            lines.append("")

    return "\n".join(lines)


def render_docs_html(
    version_tag: str,
    groups: list[dict],
    manifest_data: dict,
    e2e_cases: int | None,
) -> str:
    """Render the responsive human-and-agent /docs/ HTML page."""
    cmds = manifest_data["commands"]
    contract = manifest_data.get("contract", {})
    env_vars = manifest_data.get("environment", [])
    reads = sum(1 for c in cmds if c.get("kind") == "read-only")
    mutations = sum(1 for c in cmds if c.get("kind") == "mutation")
    locals_ = sum(1 for c in cmds if c.get("kind") == "local")
    approval_count = sum(1 for c in cmds if "operator_approval" in c)

    e2e_summary = f" · {e2e_cases:,} live E2E cases" if e2e_cases is not None else ""

    group_chips_html = "".join(
        f'<a class="group-pill" href="#group-{html.escape(g["name"])}">'
        f'<span>{html.escape(g["name"])}</span>'
        f'<b>{len(g["commands"])}</b></a>'
        for g in groups
    )

    group_sections: list[str] = []
    for grp in groups:
        gname = grp["name"]
        gname_esc = html.escape(gname)
        gdesc = html.escape(grp["description"])
        how_html = (
            f'<p class="group-how">{html.escape(grp["how_it_works"])}</p>'
            if grp["how_it_works"]
            else ""
        )
        example_html = ""
        if grp["example"]:
            example_html = (
                '<div class="cmd group-example"><pre><code>'
                f'{html.escape(grp["example"])}'
                '</code></pre><button class="copy" type="button" data-copy>Copy</button></div>'
            )

        rows_html: list[str] = []
        for cmd in grp["commands"]:
            cpath = cmd["path"]
            kind = cmd.get("kind", "local")
            auth = cmd.get("auth", "local")
            has_approval = "operator_approval" in cmd
            approval_text = approval_summary(cmd)
            cdesc = cmd.get("description", "")
            args = cmd.get("args", [])

            kind_cls = "signal" if has_approval else ("accent" if kind == "mutation" else "")
            kind_chip = f'<span class="chip {kind_cls}">{html.escape(kind)}</span>'
            auth_chip = f'<span class="chip muted">{html.escape(auth)}</span>'
            gate_chip = (
                f'<span class="chip signal">{html.escape(approval_text)}</span>'
                if approval_text
                else ""
            )
            hidden_chip = '<span class="chip muted">hidden</span>' if cmd.get("hidden") else ""

            searchable = " ".join(
                [
                    cpath,
                    cdesc,
                    kind,
                    auth,
                    approval_text,
                    *(a.get("flag") or a.get("name", "") for a in args),
                ]
            ).lower()

            detail_parts: list[str] = []
            if cmd.get("effect"):
                detail_parts.append(f"<p><strong>Effect:</strong> {html.escape(cmd['effect'])}</p>")
            if cmd.get("failure_state"):
                detail_parts.append(
                    f"<p><strong>Failure state:</strong> {html.escape(cmd['failure_state'])}</p>"
                )
            if cmd.get("requires"):
                detail_parts.append(f"<p><strong>Requires:</strong> {html.escape(cmd['requires'])}</p>")
            if cmd.get("example"):
                detail_parts.append(
                    f"<p><strong>Example:</strong> <code>{html.escape(cmd['example'])}</code></p>"
                )
            if args:
                arg_items = []
                for arg in args:
                    sig = html.escape(format_arg_spec(arg))
                    meta_bits = []
                    if arg.get("required"):
                        meta_bits.append("required")
                    if arg.get("repeatable"):
                        meta_bits.append("repeatable")
                    if arg.get("default") is not None:
                        meta_bits.append(f"default: <code>{html.escape(str(arg['default']))}</code>")
                    if arg.get("values"):
                        vals = ", ".join(f"<code>{html.escape(str(v))}</code>" for v in arg["values"])
                        meta_bits.append(f"values: {vals}")
                    meta_html = f' <span class="arg-meta">({"; ".join(meta_bits)})</span>' if meta_bits else ""
                    ahelp = html.escape((arg.get("help") or "").strip())
                    arg_items.append(
                        f"<li><code>{sig}</code>{meta_html}"
                        + (f" — {ahelp}" if ahelp else "")
                        + "</li>"
                    )
                detail_parts.append(f'<ul class="arg-list">{"".join(arg_items)}</ul>')

            details_html = ""
            if detail_parts:
                summary_label = f"{len(args)} argument{'s' if len(args) != 1 else ''}" if args else "Details"
                details_html = (
                    f'<details class="cmd-details"><summary>{summary_label}</summary>'
                    f'<div class="cmd-details-body">{"".join(detail_parts)}</div></details>'
                )

            rows_html.append(
                f'<div class="cmd-entry" data-kind="{html.escape(kind)}" '
                f'data-approval="{"1" if has_approval else "0"}" '
                f'data-search="{html.escape(searchable)}">'
                f'<div class="cmd-main">'
                f'<div class="cmd-sig"><code>orthanc {html.escape(cpath)}</code>'
                f'<div class="cmd-chips">{kind_chip}{auth_chip}{gate_chip}{hidden_chip}</div></div>'
                f'<p class="cmd-desc">{html.escape(cdesc)}</p>'
                f"{details_html}"
                f"</div></div>"
            )

        group_sections.append(
            f'<article class="group-section" id="group-{gname_esc}" data-group="{gname_esc}">'
            f'<div class="group-head">'
            f'<div><h3><a href="#group-{gname_esc}">orthanc {gname_esc}</a></h3>'
            f'<p>{gdesc}</p></div>'
            f'<span class="chip">{len(grp["commands"])} {"command" if len(grp["commands"]) == 1 else "commands"}</span>'
            f"</div>"
            f"{how_html}"
            f"{example_html}"
            f'<div class="cmd-list">{"".join(rows_html)}</div>'
            f"</article>"
        )

    exit_items = "".join(
        f"<li><code>{html.escape(str(code))}</code> — {html.escape(label)}</li>"
        for label, code in sorted(contract.get("exit_codes", {}).items(), key=lambda kv: kv[1])
    )
    error_items = "".join(f"<code>{html.escape(e)}</code> " for e in contract.get("error_types", []))
    warn_items = "".join(f"<code>{html.escape(w)}</code> " for w in contract.get("warning_codes", []))
    env_items = "".join(f"<li><code>{html.escape(ev)}</code></li>" for ev in env_vars)
    og_image_alt = html.escape(
        f"Orthanc: a Foundry CLI built for agents. {len(cmds)} commands, plan-first writes, {version_tag}."
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Docs · Orthanc</title>
  <meta name="description" content="Complete command reference, --agent JSON envelope contract, and plan-first safety guide for Orthanc {html.escape(version_tag)}.">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Orthanc">
  <meta property="og:title" content="Docs · Orthanc">
  <meta property="og:description" content="Complete command reference, --agent JSON envelope contract, and plan-first safety guide for Orthanc {html.escape(version_tag)}.">
  <meta property="og:url" content="https://orthanc.sh/docs/">
  <meta property="og:image" content="https://orthanc.sh/assets/og.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="{og_image_alt}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="Docs · Orthanc">
  <meta name="twitter:description" content="Complete command reference, --agent JSON envelope contract, and plan-first safety guide for Orthanc {html.escape(version_tag)}.">
  <meta name="twitter:image" content="https://orthanc.sh/assets/og.png">
  <meta name="twitter:image:alt" content="{og_image_alt}">
  <meta name="theme-color" content="#ffffff">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/style.css">
  <link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Documentation">
  <link rel="alternate" type="application/json" href="/agent-manifest.json" title="Agent Command Manifest">
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="masthead"><div class="wrap">
    <a class="brand" href="/">orthanc.sh</a>
    {NAV_HTML}
  </div></header>
  <main id="main" class="wrap">

<section class="changelog-page docs-intro">
  <div class="part"><span>ORT-06</span>Documentation · <span data-stable-version>{html.escape(version_tag)}</span></div>
  <div class="head">
    <h1>Documentation</h1>
    <p>{len(cmds)} commands ({reads} read-only · {mutations} plan-first writes · {locals_} local{e2e_summary}). Built from <code>orthanc --agent agent-manifest</code>.</p>
  </div>

  <div class="agent-endpoints" aria-label="Machine-readable documentation endpoints">
    <a class="endpoint-card" href="/llms.txt">
      <span class="label accent">llmstxt.org</span>
      <strong>/llms.txt</strong>
      <span>Concise markdown index &amp; group map</span>
    </a>
    <a class="endpoint-card" href="/llms-full.txt">
      <span class="label accent">Full context</span>
      <strong>/llms-full.txt</strong>
      <span>Complete markdown reference for all {len(cmds)} commands</span>
    </a>
    <a class="endpoint-card" href="/agent-manifest.json">
      <span class="label accent">JSON schema</span>
      <strong>/agent-manifest.json</strong>
      <span>Raw <code>foundry-agent-v1</code> command manifest</span>
    </a>
  </div>
</section>

<section id="quickstart">
  <div class="part"><span>ORT-06A</span>Quickstart</div>
  <div class="head"><h2>Quickstart</h2><p>Read, plan, review, apply, read back.</p></div>
  <div class="rows">
    <div class="row">
      <div class="row-head"><h3>1. Install</h3><p>Verified with SHA-256 checksums. Installs to <code>~/.local/bin</code>.</p></div>
      <div class="cmd"><pre><code>curl -fsSL https://github.com/zaycruz/orthanc/releases/latest/download/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
orthanc --version</code></pre><button class="copy" type="button" data-copy>Copy</button></div>
    </div>
    <div class="row">
      <div class="row-head"><h3>2. Configure a profile</h3><p>Store your bearer token once in the OS credential store and verify access.</p></div>
      <div class="cmd"><pre><code>orthanc onboarding
orthanc verify</code></pre><button class="copy" type="button" data-copy>Copy</button></div>
    </div>
    <div class="row">
      <div class="row-head"><h3>3. Run reads &amp; plan-first writes</h3><p>Pass <code>--agent</code> for JSON envelopes; add <code>--apply</code> when ready to execute a plan.</p></div>
      <div class="cmd"><pre><code>orthanc ontology list
orthanc --agent search "flights" --type FOLDER
orthanc folder create q3-docs -p &lt;PARENT_FOLDER_RID&gt;
orthanc folder create q3-docs -p &lt;PARENT_FOLDER_RID&gt; --apply</code></pre><button class="copy" type="button" data-copy>Copy</button></div>
    </div>
  </div>
</section>

<section id="envelope">
  <div class="part"><span>ORT-06B</span>Agent contract</div>
  <div class="head"><h2>The <code>foundry-agent-v1</code> envelope</h2><p>Every command — including argument parse errors — returns one predictable JSON object when passed <code>--agent</code>.</p></div>
  <div class="docs-grid-2">
    <div>
      <div class="cmd"><pre><code>{{
  "schema_version": "foundry-agent-v1",
  "data": {{}},
  "meta": {{}},
  "warnings": [],
  "errors": [],
  "pagination": null,
  "artifacts": []
}}</code></pre><button class="copy" type="button" data-copy>Copy</button></div>
      <p class="note">Secret-like values (tokens, credentials, sensitive headers/env vars) are automatically replaced with <code>[REDACTED]</code> before printing.</p>
    </div>
    <div class="contract-box">
      <h3>Exit codes</h3>
      <ul>{exit_items}</ul>
      <h3>Error types</h3>
      <p class="chip-flow">{error_items}</p>
      <h3>Warning codes</h3>
      <p class="chip-flow">{warn_items}</p>
      <h3>Environment variables</h3>
      <ul>{env_items}</ul>
    </div>
  </div>
</section>

<section id="safety">
  <div class="part"><span>ORT-06C</span>Safety model</div>
  <div class="head"><h2>Plan-first writes &amp; operator approval</h2><p>Mutations never change Foundry until explicitly applied.</p></div>
  <div class="points">
    <div>
      <h3>Plan by default</h3>
      <p>All {mutations} mutation commands print the exact request verb, path, and body as a plan until you pass <code>--apply</code>.</p>
    </div>
    <div>
      <h3>Explicit <code>--yes</code></h3>
      <p>Guarded writes under <code>--agent</code>, and destructive or irreversible writes in every mode, require <code>--yes</code> in addition to <code>--apply</code>.</p>
    </div>
    <div>
      <h3>Operator approval</h3>
      <p>{approval_count} high-impact commands carry <code>operator_approval</code> metadata in <code>agent-manifest.json</code> with <code>operator_approval_scope</code> (<code>always</code> or branch-scoped).</p>
    </div>
    <div>
      <h3>Read-only profiles</h3>
      <p>Mark any profile read-only with <code>orthanc configure profile set PROFILE --read-only</code> to fail closed on mutations before credentials load.</p>
    </div>
  </div>
</section>

<section id="commands">
  <div class="part"><span>ORT-06D</span>Command reference</div>
  <div class="head"><h2>All {len(cmds)} commands</h2><p>Filter by command name, flag, description, or execution kind across {len(groups)} top-level groups.</p></div>

  <div class="filter-bar">
    <label class="skip" for="docs-search">Filter commands</label>
    <input id="docs-search" class="filter-input" type="search" placeholder="Filter commands, flags, or descriptions (e.g. aip-agents, --apply, ontology)..." autocomplete="off">
    <div class="filter-chips" role="group" aria-label="Filter by command kind">
      <button type="button" class="filter-btn active" data-filter-kind="all">All ({len(cmds)})</button>
      <button type="button" class="filter-btn" data-filter-kind="read-only">Read-only ({reads})</button>
      <button type="button" class="filter-btn" data-filter-kind="mutation">Mutation ({mutations})</button>
      <button type="button" class="filter-btn" data-filter-kind="local">Local ({locals_})</button>
      <button type="button" class="filter-btn" data-filter-kind="approval">Approval-gated ({approval_count})</button>
    </div>
  </div>
  <p id="docs-filter-status" class="note">Showing {len(cmds)} of {len(cmds)} commands across {len(groups)} groups.</p>

  <nav class="group-index" aria-label="Command groups">{group_chips_html}</nav>

  <div class="groups-container">
    {"".join(group_sections)}
  </div>
</section>

  </main>
  {FOOTER_HTML}
  <script src="/site.js" defer></script>
  <script>
  (function () {{
    var input = document.getElementById('docs-search');
    var buttons = document.querySelectorAll('[data-filter-kind]');
    var status = document.getElementById('docs-filter-status');
    var groups = document.querySelectorAll('.group-section');
    var entries = document.querySelectorAll('.cmd-entry');
    var activeKind = 'all';

    function applyFilter() {{
      var q = (input ? input.value : '').trim().toLowerCase();
      var visibleCmds = 0;
      var visibleGroups = 0;

      groups.forEach(function (group) {{
        var groupRows = group.querySelectorAll('.cmd-entry');
        var groupVisible = 0;
        groupRows.forEach(function (row) {{
          var kind = row.getAttribute('data-kind');
          var approval = row.getAttribute('data-approval') === '1';
          var text = row.getAttribute('data-search') || '';
          var kindOk =
            activeKind === 'all' ||
            (activeKind === 'approval' ? approval : kind === activeKind);
          var textOk = !q || text.indexOf(q) !== -1;
          var show = kindOk && textOk;
          row.hidden = !show;
          if (show) {{
            groupVisible++;
            visibleCmds++;
          }}
        }});
        group.hidden = groupVisible === 0;
        if (groupVisible > 0) visibleGroups++;
      }});

      if (status) {{
        status.textContent = 'Showing ' + visibleCmds + ' of ' + entries.length +
          ' commands across ' + visibleGroups + ' groups.';
      }}
    }}

    if (input) input.addEventListener('input', applyFilter);
    buttons.forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        activeKind = btn.getAttribute('data-filter-kind');
        buttons.forEach(function (b) {{ b.classList.toggle('active', b === btn); }});
        applyFilter();
      }});
    }});
  }})();
  </script>
</body>
</html>
"""


def build_sitemap_xml(site_url: str) -> str:
    """Build valid XML sitemap for all human and agent-facing routes."""
    paths = [
        "/",
        "/vs/",
        "/docs/",
        "/compare/",
        "/changelog/",
        "/security/",
        "/llms.txt",
        "/llms-full.txt",
        "/agent-manifest.json",
    ]
    urlset = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for path in paths:
        url_el = ET.SubElement(urlset, "url")
        loc_el = ET.SubElement(url_el, "loc")
        loc_el.text = f"{site_url}{path}"
    ET.indent(urlset, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(urlset, encoding="unicode") + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bin",
        default=shutil.which("orthanc") or "orthanc",
        help="Path to the orthanc binary (default: orthanc on PATH)",
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "docs",
        help="Output docs directory (default: <repo>/docs)",
    )
    parser.add_argument(
        "--site-url",
        default="https://orthanc.sh",
        help="Canonical base URL (default: https://orthanc.sh)",
    )
    parser.add_argument(
        "--e2e-dir",
        type=Path,
        default=None,
        help="Optional path to e2e/cases directory to count live test cases",
    )
    parser.add_argument(
        "--e2e-cases",
        type=int,
        default=None,
        help="Optional explicit E2E case count when --e2e-dir is not passed",
    )
    args = parser.parse_args()

    site_url = args.site_url.rstrip("/")
    docs_dir: Path = args.docs_dir
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "docs").mkdir(parents=True, exist_ok=True)

    e2e_cases = count_e2e_cases(args.e2e_dir) if args.e2e_dir else args.e2e_cases

    with tempfile.TemporaryDirectory(prefix="orthanc-docs-gen-") as home_dir:
        version_out = run_offline(args.bin, ["--version"], home_dir).strip()
        version_num = version_out.split()[-1].lstrip("v")
        version_tag = f"v{version_num}"

        manifest_raw = run_offline(args.bin, ["--agent", "agent-manifest"], home_dir)
        manifest_obj = json.loads(manifest_raw)
        manifest_data = manifest_obj["data"]

        root_help = run_offline(args.bin, ["--help"], home_dir)
        root_descs = parse_root_help_descriptions(root_help)

        # Verify every top-level group/command responds cleanly to --help.
        top_names = sorted({c["path"].split()[0] for c in manifest_data["commands"]})
        for top in top_names:
            run_offline(args.bin, [top, "--help"], home_dir)

    groups = group_commands(manifest_data, root_descs)

    (docs_dir / "agent-manifest.json").write_text(
        json.dumps(manifest_obj, indent=2) + "\n", encoding="utf-8"
    )
    (docs_dir / "llms.txt").write_text(
        build_llms_txt(version_tag, site_url, groups, manifest_data), encoding="utf-8"
    )
    (docs_dir / "llms-full.txt").write_text(
        build_llms_full_txt(version_tag, version_num, site_url, groups, manifest_data),
        encoding="utf-8",
    )
    (docs_dir / "docs" / "index.html").write_text(
        render_docs_html(version_tag, groups, manifest_data, e2e_cases),
        encoding="utf-8",
    )
    (docs_dir / "sitemap.xml").write_text(
        build_sitemap_xml(site_url), encoding="utf-8"
    )

    print(
        f"Generated docs for {version_tag}: "
        f"{len(manifest_data['commands'])} commands across {len(groups)} groups"
        + (f", {e2e_cases} E2E cases" if e2e_cases is not None else "")
    )


if __name__ == "__main__":
    main()
