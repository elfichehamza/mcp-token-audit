#!/usr/bin/env python3
"""Offline static heuristic estimator for MCP schema token tax from a .mcp.json file.

Zero external dependencies (Python 3.9+ stdlib only). Never connects to MCP servers,
never executes commands declared in config, and never reads or emits secret fields
such as `env`, `headers`, `args`, `command`, or `url`.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

__version__ = "1.0.0"

DISCLAIMER_FR = (
    "Estimation heuristique statique hors-ligne à partir du fichier de configuration "
    "(aucune connexion aux serveurs MCP, aucune tokenisation temps réel)."
)


def _load_json_file(path: Path, label: str) -> Any:
    if not path.is_file():
        raise ValueError(f"{label} introuvable : {path.name}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} JSON invalide ({path.name}) : {exc}") from exc


def _extract_servers_map(data: Any, config_name: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError(f"Structure JSON attendue (objet) dans {config_name}")
    if "mcpServers" in data:
        servers = data["mcpServers"]
    elif "servers" in data:
        servers = data["servers"]
    else:
        raise ValueError(
            f"Clé 'mcpServers' ou 'servers' absente dans {config_name}"
        )
    if not isinstance(servers, dict):
        raise ValueError(
            f"La section serveurs dans {config_name} doit être un objet JSON"
        )
    return servers


def _compute_verdict(active_servers: int, exact_tools: int | None = None) -> str:
    if exact_tools is not None:
        if exact_tools < 10:
            return "OK_LIGHT (proxy inutile)"
        if exact_tools >= 30:
            return "BLOAT_RISK (proxy BM25 recommandé)"
        return "MODERATE (surveiller)"
    if active_servers <= 2:
        return "OK_LIGHT (proxy inutile)"
    if active_servers >= 5:
        return "BLOAT_RISK (proxy BM25 recommandé)"
    return "MODERATE (surveiller)"


def _inspect_tools_export(tools_path: Path) -> dict[str, Any]:
    raw = _load_json_file(tools_path, "Fichier d'export outils")
    if isinstance(raw, dict) and isinstance(raw.get("tools"), list):
        tools_list = raw["tools"]
    elif isinstance(raw, list):
        tools_list = raw
    else:
        raise ValueError(
            f"Format --tools-file invalide dans {tools_path.name} "
            "(attendu : tableau JSON ou objet avec clé 'tools')"
        )
    total_chars = sum(len(json.dumps(item, ensure_ascii=False, separators=(",", ":"))) for item in tools_list)
    est_tokens_chars_div4 = math.ceil(total_chars / 4) if total_chars > 0 else 0
    return {
        "tools_file": tools_path.name,
        "declared_tools_count": len(tools_list),
        "serialized_chars": total_chars,
        "estimated_tokens_chars_div4": est_tokens_chars_div4,
    }


def audit_mcp_config(
    cfg_path: Path,
    avg_tools_per_server: int = 10,
    tok_min: int = 550,
    tok_max: int = 1400,
    tools_file: Path | None = None,
) -> dict[str, Any]:
    """Compute an offline static heuristic estimate without exposing config secrets."""
    if avg_tools_per_server < 1:
        raise ValueError("--avg-tools doit être >= 1")
    if tok_min < 1 or tok_max < tok_min:
        raise ValueError("Plage tokens invalide (--tok-min >= 1 et --tok-max >= --tok-min)")

    data = _load_json_file(cfg_path, "Fichier de configuration MCP")
    servers = _extract_servers_map(data, cfg_path.name)

    # Privacy-by-design: read ONLY each server key name and the boolean `disabled` flag.
    # Never read, store, or emit `env`, `headers`, `args`, `command`, `url`, or arbitrary keys.
    active_names: list[str] = []
    disabled_names: list[str] = []
    for name, entry in servers.items():
        if not isinstance(name, str):
            continue
        is_disabled = isinstance(entry, dict) and bool(entry.get("disabled") is True)
        if is_disabled:
            disabled_names.append(name)
        else:
            active_names.append(name)

    active_names.sort()
    disabled_names.sort()
    active_count = len(active_names)
    disabled_count = len(disabled_names)

    if tools_file is not None:
        tools_info = _inspect_tools_export(tools_file)
        tool_count = tools_info["declared_tools_count"]
        estimation_mode = "static_tools_export_heuristic"
        low_tok = tool_count * tok_min
        high_tok = tool_count * tok_max
        verdict = _compute_verdict(active_count, exact_tools=tool_count)
    else:
        tools_info = None
        tool_count = active_count * avg_tools_per_server
        estimation_mode = "static_heuristic"
        low_tok = tool_count * tok_min
        high_tok = tool_count * tok_max
        verdict = _compute_verdict(active_count, exact_tools=None)

    result: dict[str, Any] = {
        "tool": "mcp-token-audit",
        "version": __version__,
        "estimation_mode": estimation_mode,
        "disclaimer": DISCLAIMER_FR,
        "config_file": cfg_path.name,
        "active_servers": active_count,
        "disabled_servers": disabled_count,
        "active_server_names": active_names,
        "assumptions": {
            "avg_tools_per_server": avg_tools_per_server,
            "tokens_per_tool_range": [tok_min, tok_max],
            "reference": "AWS Builders MCP Tool Design (550-1400 tok/tool)",
        },
        "estimated_tools": tool_count,
        "estimated_schema_tokens_range": [low_tok, high_tok],
        "verdict": verdict,
    }
    if tools_info is not None:
        result["tools_export"] = tools_info
    return result


def format_text_report(report: dict[str, Any]) -> str:
    low, high = report["estimated_schema_tokens_range"]
    lines = [
        f"mcp-token-audit v{report['version']} ({report['estimation_mode']})",
        f"Note : {report['disclaimer']}",
        f"Config : {report['config_file']}",
        f"Serveurs actifs : {report['active_servers']} (désactivés : {report['disabled_servers']})",
        f"Noms actifs : {', '.join(report['active_server_names']) if report['active_server_names'] else '(aucun)'}",
    ]
    if "tools_export" in report:
        te = report["tools_export"]
        lines.append(
            f"Export outils ({te['tools_file']}) : {te['declared_tools_count']} outils déclarés "
            f"(~{te['estimated_tokens_chars_div4']} tok heuristique chars/4)"
        )
    else:
        lines.append(
            f"Outils estimés (x{report['assumptions']['avg_tools_per_server']}/serveur) : "
            f"{report['estimated_tools']}"
        )
    low_fmt = f"{low:,}".replace(",", " ")
    high_fmt = f"{high:,}".replace(",", " ")
    lines.append(
        f"Taxe schémas estimée (tour 0, AWS {report['assumptions']['tokens_per_tool_range'][0]}"
        f"-{report['assumptions']['tokens_per_tool_range'][1]} tok/outil) : "
        f"{low_fmt} à {high_fmt} tokens"
    )
    lines.append(f"Verdict : {report['verdict']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp_token_audit.py",
        description=(
            "Estimateur heuristique statique hors-ligne de la taxe tokens des schémas MCP "
            "à partir d'un fichier .mcp.json (0 dépendance, 0 secret émis)."
        ),
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=".mcp.json",
        help="Chemin vers le fichier .mcp.json (défaut : .mcp.json)",
    )
    parser.add_argument(
        "--avg-tools",
        type=int,
        default=10,
        help="Nombre moyen d'outils estimé par serveur actif (défaut : 10)",
    )
    parser.add_argument(
        "--tok-min",
        type=int,
        default=550,
        help="Borne basse tokens par schéma outil, référence AWS (défaut : 550)",
    )
    parser.add_argument(
        "--tok-max",
        type=int,
        default=1400,
        help="Borne haute tokens par schéma outil, référence AWS (défaut : 1400)",
    )
    parser.add_argument(
        "--tools-file",
        type=Path,
        default=None,
        help=(
            "Export JSON local optionnel des schémas d'outils (tableau ou objet {'tools': [...]}) "
            "pour compter exactement les outils déclarés (estimation heuristique chars/4)."
        ),
    )
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Format de sortie (défaut : json)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        report = audit_mcp_config(
            Path(args.config),
            avg_tools_per_server=args.avg_tools,
            tok_min=args.tok_min,
            tok_max=args.tok_max,
            tools_file=args.tools_file,
        )
    except ValueError as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 2

    if args.format == "text":
        print(format_text_report(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
