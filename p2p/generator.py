"""Gerador de redes P2P aleatorias e validas.

Usado pela interface para criar topologias diferentes na hora da
apresentacao. O algoritmo monta uma arvore geradora aleatoria (garante
conectividade), adiciona arestas extras respeitando o grau maximo e tenta
satisfazer o grau minimo. Tenta varias vezes ate obter uma rede valida.
"""

from __future__ import annotations

import random

from .network import MAX_NEIGHBORS_RULE, MIN_NEIGHBORS_RULE, Network


def generate_network(
    num_nodes: int,
    min_neighbors: int,
    max_neighbors: int,
    num_resources: int | None = None,
    seed: int | None = None,
    strict_degree_rule: bool = False,
) -> dict:
    """Gera e valida uma rede aleatoria, devolvendo o formato canonico.

    ``strict_degree_rule=True`` restringe os limites a 2-3 vizinhos por no.
    """
    num_nodes = max(3, int(num_nodes))
    min_neighbors = int(min_neighbors)
    max_neighbors = int(max_neighbors)

    if min_neighbors < 1:
        raise ValueError("min_neighbors deve ser pelo menos 1 (rede conexa).")
    if strict_degree_rule and min_neighbors < MIN_NEIGHBORS_RULE:
        raise ValueError(
            f"Regra 2-3 ativada: min_neighbors deve ser pelo menos "
            f"{MIN_NEIGHBORS_RULE}."
        )
    if strict_degree_rule and max_neighbors > MAX_NEIGHBORS_RULE:
        raise ValueError(
            f"Regra 2-3 ativada: max_neighbors deve ser no maximo "
            f"{MAX_NEIGHBORS_RULE}."
        )
    if max_neighbors < min_neighbors:
        raise ValueError("max_neighbors deve ser maior ou igual a min_neighbors.")

    max_neighbors = min(max_neighbors, num_nodes - 1)
    min_neighbors = min(min_neighbors, max_neighbors)

    if num_resources is None:
        num_resources = num_nodes * 2
    num_resources = max(num_nodes, int(num_resources))

    rng = random.Random(seed) if seed is not None else random.Random()
    ids = [f"n{i + 1}" for i in range(num_nodes)]

    for _ in range(2000):
        graph = _try_generate(ids, min_neighbors, max_neighbors, rng)
        if graph is None:
            continue

        nodes = {node_id: [] for node_id in ids}
        resource_ids = [f"r{i + 1}" for i in range(num_resources)]
        rng.shuffle(resource_ids)

        # Cada no recebe ao menos um recurso.
        for node_id in ids:
            nodes[node_id].append(resource_ids.pop())
        while resource_ids:
            nodes[rng.choice(ids)].append(resource_ids.pop())

        config = {
            "num_nodes": num_nodes,
            "min_neighbors": min_neighbors,
            "max_neighbors": max_neighbors,
            "nodes": [
                {"id": node_id, "resources": sorted(res)} 
                for node_id, res in nodes.items()
            ],
            "edges": [sorted(edge) for edge in graph],
        }

        if not Network.from_config(config, strict_degree_rule).validate():
            return config

    raise ValueError(
        "Nao foi possivel gerar uma rede valida com esses parametros. "
        "Tente aumentar o numero de nos ou o grau maximo."
    )


def _try_generate(
    ids: list[str], min_neighbors: int, max_neighbors: int, rng: random.Random
) -> set[frozenset[str]] | None:
    """Uma tentativa de montar o grafo. Retorna None se falhar."""
    degree = {node_id: 0 for node_id in ids}
    edges: set[frozenset[str]] = set()

    def add_edge(a: str, b: str) -> None:
        key = frozenset((a, b))
        if a == b or key in edges:
            return
        edges.add(key)
        degree[a] += 1
        degree[b] += 1

    # 1) Arvore geradora aleatoria -> conectividade garantida.
    order = ids[:]
    rng.shuffle(order)
    connected = [order[0]]
    for node_id in order[1:]:
        candidates = [u for u in connected if degree[u] < max_neighbors]
        if not candidates:
            return None
        add_edge(rng.choice(candidates), node_id)
        connected.append(node_id)

    # 2) Arestas extras aleatorias para diversificar a topologia.
    pairs = [
        (ids[i], ids[j]) for i in range(len(ids)) for j in range(i + 1, len(ids))
    ]
    rng.shuffle(pairs)
    for a, b in pairs:
        if degree[a] < max_neighbors and degree[b] < max_neighbors:
            if rng.random() < 0.35:
                add_edge(a, b)

    # 3) Corrige nos abaixo do grau minimo.
    for _ in range(len(ids) * 4):
        low = [node_id for node_id in ids if degree[node_id] < min_neighbors]
        if not low:
            break
        node_id = rng.choice(low)
        candidates = [
            other
            for other in ids
            if other != node_id
            and degree[other] < max_neighbors
            and frozenset((node_id, other)) not in edges
        ]
        if not candidates:
            return None
        add_edge(node_id, rng.choice(candidates))

    if any(degree[node_id] < min_neighbors for node_id in ids):
        return None

    return edges
