"""Modelo da rede P2P e todas as validacoes exigidas pelo trabalho.

A rede e nao estruturada e nao direcionada: se A e vizinho de B entao B e
vizinho de A. Cada no guarda apenas a lista dos seus vizinhos imediatos e a
lista de recursos que compartilha.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


class NetworkError(Exception):
    """Erro fatal ao construir uma rede a partir de uma configuracao."""


# Regra fixa do trabalho: cada no deve ter entre 2 e 3 vizinhos.
MIN_NEIGHBORS_RULE = 2
MAX_NEIGHBORS_RULE = 3


@dataclass
class Node:
    """Um no (computador) da rede P2P."""

    id: str
    resources: list[str] = field(default_factory=list)
    neighbors: set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "resources": sorted(self.resources),
            "neighbors": sorted(self.neighbors),
        }


class Network:
    """Representa a rede P2P inteira (nos + arestas)."""

    def __init__(
        self,
        num_nodes: int,
        min_neighbors: int,
        max_neighbors: int,
        nodes: dict[str, Node],
        edges: list[tuple[str, str]],
    ) -> None:
        self.num_nodes = num_nodes
        self.min_neighbors = min_neighbors
        self.max_neighbors = max_neighbors
        self.nodes = nodes
        # Guarda arestas normalizadas (sem duplicatas e sem auto-laco).
        self.edges: set[frozenset[str]] = set()
        for a, b in edges:
            if a == b:
                continue
            self.edges.add(frozenset((a, b)))
        self._rebuild_adjacency()

    # ------------------------------------------------------------------
    # Construcao
    # ------------------------------------------------------------------
    @classmethod
    def from_config(cls, config: dict) -> "Network":
        """Cria a rede a partir de um dicionario no formato canonico.

        Formato esperado::

            {
              "num_nodes": 12,
              "min_neighbors": 2,
              "max_neighbors": 3,
              "nodes": [{"id": "n1", "resources": ["r1", "r2"]}, ...],
              "edges": [["n1", "n2"], ["n1", "n3"], ...]
            }
        """
        nodes: dict[str, Node] = {}
        for item in config.get("nodes", []):
            node_id = str(item["id"])
            resources = [str(r) for r in item.get("resources", [])]
            nodes[node_id] = Node(id=node_id, resources=resources)

        edges: list[tuple[str, str]] = []
        for edge in config.get("edges", []):
            a, b = str(edge[0]), str(edge[1])
            nodes.setdefault(a, Node(id=a))
            nodes.setdefault(b, Node(id=b))
            edges.append((a, b))

        return cls(
            num_nodes=int(config.get("num_nodes", len(nodes))),
            min_neighbors=int(config.get("min_neighbors", 1)),
            max_neighbors=int(config.get("max_neighbors", len(nodes) - 1)),
            nodes=nodes,
            edges=edges,
        )

    def _rebuild_adjacency(self) -> None:
        for node in self.nodes.values():
            node.neighbors = set()
        for edge in self.edges:
            a, b = tuple(edge)
            self.nodes[a].neighbors.add(b)
            self.nodes[b].neighbors.add(a)

    # ------------------------------------------------------------------
    # Validacao (Requisito II)
    # ------------------------------------------------------------------
    def validate(self) -> list[str]:
        """Retorna uma lista de mensagens de erro. Lista vazia = rede valida.

        Verifica:
          1. numero de nos coerente com num_nodes;
          2. rede conexa (sem particoes);
          3. grau de cada no dentro de [min_neighbors, max_neighbors];
          4. nenhum no sem recursos;
          5. nenhuma aresta de um no para ele mesmo;
          6. ids de recursos unicos.
        """
        errors: list[str] = []

        if len(self.nodes) != self.num_nodes:
            errors.append(
                f"O arquivo declara num_nodes={self.num_nodes}, "
                f"mas foram encontrados {len(self.nodes)} nos."
            )

        if self.min_neighbors < MIN_NEIGHBORS_RULE:
            errors.append(
                f"min_neighbors deve ser pelo menos {MIN_NEIGHBORS_RULE} "
                "(regra do trabalho: de 2 a 3 vizinhos)."
            )

        if self.max_neighbors > MAX_NEIGHBORS_RULE:
            errors.append(
                f"max_neighbors deve ser no maximo {MAX_NEIGHBORS_RULE} "
                "(regra do trabalho: de 2 a 3 vizinhos)."
            )

        if self.max_neighbors < self.min_neighbors:
            errors.append(
                "max_neighbors deve ser maior ou igual a min_neighbors."
            )

        if self.num_nodes > 1 and self.max_neighbors > self.num_nodes - 1:
            errors.append(
                "max_neighbors nao pode ser maior que num_nodes - 1."
            )

        # Auto-arestas.
        for a, b in self.edges:
            if a == b:
                errors.append(f"Aresta invalida de '{a}' para ele mesmo.")

        # Nos sem recursos.
        for node in self.nodes.values():
            if not node.resources:
                errors.append(f"O no '{node.id}' nao possui recursos.")

        # Recursos com id duplicado.
        seen: dict[str, str] = {}
        for node in self.nodes.values():
            for resource in node.resources:
                if resource in seen and seen[resource] != node.id:
                    errors.append(
                        f"Recurso '{resource}' aparece nos nos "
                        f"'{seen[resource]}' e '{node.id}' (ids devem ser unicos)."
                    )
                else:
                    seen[resource] = node.id

        # Limites de vizinhanca.
        for node in self.nodes.values():
            degree = len(node.neighbors)
            if degree < self.min_neighbors:
                errors.append(
                    f"O no '{node.id}' tem {degree} vizinho(s), abaixo do "
                    f"minimo de {self.min_neighbors}."
                )
            elif degree > self.max_neighbors:
                errors.append(
                    f"O no '{node.id}' tem {degree} vizinho(s), acima do "
                    f"maximo de {self.max_neighbors}."
                )

        # Conectividade.
        if self.nodes and not self.is_connected():
            errors.append(
                "A rede esta particionada: nem todos os nos estao conectados."
            )

        return errors

    def is_connected(self) -> bool:
        """True se existe caminho entre qualquer par de nos (BFS)."""
        if not self.nodes:
            return True
        start = next(iter(self.nodes))
        visited: set[str] = {start}
        queue: deque[str] = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in self.nodes[current].neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return len(visited) == len(self.nodes)

    # ------------------------------------------------------------------
    # Utilitarios
    # ------------------------------------------------------------------
    def find_resource(self, resource_id: str) -> list[str]:
        """Retorna os nos que possuem o recurso (normalmente 0 ou 1)."""
        return [
            node.id
            for node in self.nodes.values()
            if resource_id in node.resources
        ]

    def all_resources(self) -> list[str]:
        resources: set[str] = set()
        for node in self.nodes.values():
            resources.update(node.resources)
        return sorted(resources)

    def shortest_path(self, origin: str, target: str) -> list[str]:
        """Caminho mais curto (BFS) entre dois nos. Usado apenas como apoio."""
        if origin == target:
            return [origin]
        parent: dict[str, str] = {origin: origin}
        queue: deque[str] = deque([origin])
        while queue:
            current = queue.popleft()
            for neighbor in sorted(self.nodes[current].neighbors):
                if neighbor in parent:
                    continue
                parent[neighbor] = current
                if neighbor == target:
                    path = [target]
                    while path[-1] != origin:
                        path.append(parent[path[-1]])
                    return list(reversed(path))
                queue.append(neighbor)
        return []

    def to_dict(self) -> dict:
        return {
            "num_nodes": self.num_nodes,
            "min_neighbors": self.min_neighbors,
            "max_neighbors": self.max_neighbors,
            "nodes": [
                {"id": node.id, "resources": sorted(node.resources)}
                for node in self.nodes.values()
            ],
            "edges": [sorted(edge) for edge in self.edges],
        }
