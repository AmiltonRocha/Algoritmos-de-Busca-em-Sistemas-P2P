"""Leitura e normalizacao dos arquivos de configuracao da rede.

Suporta tres formatos:
  * JSON  (.json)
  * YAML  (.yaml / .yml)
  * Texto simples (.txt) no formato mostrado no enunciado.

Todos os formatos sao convertidos para o formato canonico descrito em
``Network.from_config``.
"""

from __future__ import annotations

import json
import os

import yaml


def _as_list(value) -> list[str]:
    """Converte 'r1, r2' ou ['r1', 'r2'] em ['r1', 'r2']."""
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return [str(item).strip() for item in value if str(item).strip()]


def normalize_config(raw: dict) -> dict:
    """Converte um dicionario cru em formato canonico (nodes + edges)."""
    if not isinstance(raw, dict):
        raise ValueError("A configuracao deve ser um objeto/dicionario.")

    nodes: dict[str, list[str]] = {}

    # Formato com 'resources' como dicionario: {n1: [r1, r2], ...}
    resources = raw.get("resources")
    if isinstance(resources, dict):
        for node_id, res in resources.items():
            nodes[str(node_id)] = _as_list(res)

    # Formato com 'nodes' como lista de objetos.
    for item in raw.get("nodes", []) or []:
        if isinstance(item, str):
            nodes.setdefault(item, [])
            continue
        node_id = str(item["id"])
        nodes[node_id] = _as_list(item.get("resources", []))

    # Arestas.
    edges: list[list[str]] = []
    for edge in raw.get("edges", []) or []:
        if isinstance(edge, str):
            parts = [p.strip() for p in edge.split(",") if p.strip()]
        else:
            parts = [str(p) for p in edge]
        if len(parts) != 2:
            raise ValueError(
                f"Aresta mal formada: {edge!r} (use dois nos, ex.: 'n1, n2')."
            )
        edges.append(parts)

    # Garante que todo no citado em aresta exista.
    for a, b in edges:
        nodes.setdefault(a, [])
        nodes.setdefault(b, [])

    num_nodes = int(raw.get("num_nodes", len(nodes)))
    min_neighbors = int(raw.get("min_neighbors", 1))
    max_neighbors = int(raw.get("max_neighbors", max(1, num_nodes - 1)))

    return {
        "num_nodes": num_nodes,
        "min_neighbors": min_neighbors,
        "max_neighbors": max_neighbors,
        "nodes": [
            {"id": node_id, "resources": resources}
            for node_id, resources in nodes.items()
        ],
        "edges": edges,
    }


def parse_txt(text: str) -> dict:
    """Interpreta o formato de texto simples do enunciado.

    Exemplo::

        num_nodes: 12
        min_neighbors: 2
        max_neighbors: 4
        resources:
            n1: r1, r2, r3
            n2: r4, r5
        edges:
            n1, n2
            n1, n3
    """
    raw: dict = {"resources": {}, "edges": []}
    section: str | None = None

    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue

        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        lower = stripped.lower()

        if lower in ("resources:", "recursos:"):
            section = "resources"
            continue
        if lower in ("edges:", "arestas:"):
            section = "edges"
            continue

        if indent > 0 and section == "resources" and ":" in stripped:
            node_id, res = stripped.split(":", 1)
            raw["resources"][node_id.strip()] = _as_list(res)
            continue

        if indent > 0 and section == "edges":
            parts = [p.strip() for p in stripped.split(",") if p.strip()]
            raw["edges"].append(parts)
            continue

        # Chave de nivel superior: reinicia a secao corrente.
        if ":" in stripped:
            section = None
            key, value = stripped.split(":", 1)
            key = key.strip().lower()
            value = value.strip()
            if key in ("num_nodes", "min_neighbors", "max_neighbors"):
                raw[key] = int(value)

    return raw


SUPPORTED_EXTENSIONS = (".json", ".yaml", ".yml", ".txt")


def parse_config_text(text: str, filename: str) -> dict:
    """Interpreta o conteudo de um arquivo conforme a extensao do nome."""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".json":
        raw = json.loads(text)
    elif ext in (".yaml", ".yml"):
        raw = yaml.safe_load(text)
    elif ext == ".txt":
        raw = parse_txt(text)
    else:
        raise ValueError(
            f"Extensao de arquivo nao suportada: '{ext}' "
            f"(use {', '.join(SUPPORTED_EXTENSIONS)})."
        )
    return normalize_config(raw)


def load_config_file(path: str) -> dict:
    """Le um arquivo (.json/.yaml/.yml/.txt) e devolve o formato canonico."""
    with open(path, "r", encoding="utf-8") as handle:
        return parse_config_text(handle.read(), path)
