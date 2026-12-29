# `mcp-token-audit`

Utilitaire Python **0 dépendance** (licence **MIT**, `0 €`) pour auditer hors-ligne la configuration `.mcp.json` de tes serveurs MCP et estimer la taxe tokens de leurs schémas au tour 0.

> **Nature de l'outil : estimateur heuristique statique hors-ligne**
>
> - **Ce que l'outil fait :**
>   - Compte **exactement** les serveurs déclarés dans `mcpServers` ou `servers` (en séparant les serveurs actifs et ceux marqués `"disabled": true`).
>   - Projette une fourchette **heuristique statique** de tokens de schémas au tour 0 (par défaut `10` outils/serveur × `550–1 400` tokens/outil, plage issue de l'audit AWS Builders).
>   - Avec `--tools-file <export.json>`, compte exactement les définitions d'outils d'un export JSON local et calcule une estimation heuristique `chars/4` en complément de la plage AWS.
>   - **Vie privée par conception :** lit uniquement le nom de clé du serveur et le drapeau booléen `disabled`. Les champs `env`, `headers`, `args`, `command`, `url` et les chemins locaux complets ne sont **jamais** émis dans la sortie.
> - **Ce que l'outil ne fait PAS :**
>   - Ne démarre et ne se connecte à **aucun** serveur MCP.
>   - N'effectue **aucun** appel réseau.
>   - N'exécute **aucune** tokenisation temps réel spécifique à un modèle LLM (ce n'est pas `tiktoken` ni un compteur d'API fournisseur).

---

## Utilisation rapide

```bash
# Audit JSON standard (estimation heuristique statique)
python3 mcp_token_audit.py .mcp.json

# Sortie texte lisible
python3 mcp_token_audit.py .mcp.json --format text

# Ajuster l'hypothèse de nombre moyen d'outils par serveur actif
python3 mcp_token_audit.py .mcp.json --avg-tools 12

# Compter exactement les outils d'un export JSON local (toujours hors-ligne)
python3 mcp_token_audit.py .mcp.json --tools-file fixtures/sample_tools_export.json
```

### Exemple de sortie JSON (`fixtures/bloat_6_servers_with_disabled.mcp.json`)

```json
{
  "tool": "mcp-token-audit",
  "version": "1.0.0",
  "estimation_mode": "static_heuristic",
  "disclaimer": "Estimation heuristique statique hors-ligne à partir du fichier de configuration (aucune connexion aux serveurs MCP, aucune tokenisation temps réel).",
  "config_file": "bloat_6_servers_with_disabled.mcp.json",
  "active_servers": 5,
  "disabled_servers": 1,
  "active_server_names": [
    "docs-search",
    "git-local",
    "issue-tracker",
    "object-storage",
    "web-browser"
  ],
  "assumptions": {
    "avg_tools_per_server": 10,
    "tokens_per_tool_range": [550, 1400],
    "reference": "AWS Builders MCP Tool Design (550-1400 tok/tool)"
  },
  "estimated_tools": 50,
  "estimated_schema_tokens_range": [27500, 70000],
  "verdict": "BLOAT_RISK (proxy BM25 recommandé)"
}
```

---

## Références & sources primaires

- **AWS Builders — MCP Token Cost :** <https://dev.to/aws-builders/mcp-token-cost-i-cut-my-mcp-server-from-15-tools-to-4-cek> (`550` à `1 400` tokens par schéma outil)
- **PayPal SCOUT (arXiv / APIdays) :** <https://arxiv.org/abs/2608.23992> · <https://apidays.beehiiv.com/p/paypal-cut-mcp-context-from-140-200-tokens-to-1-300> (`140 200 → 1 300` tokens, `-99 %`)
- **Alternatives Open Source (0 €) :**
  - [`KGT24k/mcp-tool-search`](https://github.com/KGT24k/mcp-tool-search) (`50` schémas `~10 000` tok → `4` outils proxy `~600` tok, `-85 %` à `-96 %`)
  - [`smart-mcp-proxy/mcpproxy-go`](https://github.com/smart-mcp-proxy/mcpproxy-go) (indexation BM25 locale + quarantaine de sécurité)

## 2 limites honnêtes

1. **Inutile sous 1 à 2 serveurs MCP légers (`< 10` outils) :** un proxy ajoute un aller-retour sans gain net.
2. **Ne réduit que la taxe des schémas au tour 0 :** les sorties retournées par chaque appel d'outil (gros JSON) consomment toujours du contexte.

## Tests (stdlib uniquement)

```bash
python3 -m unittest discover -s tests -v
```

---

## English summary

`mcp-token-audit` is a zero-dependency, MIT-licensed **offline static heuristic estimator** for MCP schema token tax. It counts active vs. disabled servers in `.mcp.json` (never reading or emitting `env`, `headers`, `args`, `command`, `url`, or full file paths) and estimates turn-0 schema token overhead using AWS Builders' published `550–1,400 tokens/tool` range. Optional `--tools-file` counts exact declared tools from a local JSON export using a `chars/4` heuristic. It performs **no** network calls, **no** MCP server connections, and **no** live LLM tokenization.

## Licence

MIT — © 2026 Factor Desk. Voir [LICENSE](LICENSE).
