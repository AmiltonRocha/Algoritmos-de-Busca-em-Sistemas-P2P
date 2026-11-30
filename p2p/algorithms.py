"""Algoritmos de busca: flooding e random walk com backtracking.

Cada busca devolve um ``SearchResult`` contendo o resumo (mensagens, nos
envolvidos, se encontrou e onde) e uma lista de *eventos* que a interface
usa para animar a busca passo a passo.

Convencao de contagem de mensagens
----------------------------------
Uma mensagem = uma transmissao de requisicao/resposta por uma aresta.
  * flooding: cada repasse da requisicao + cada salto da resposta de volta.
  * random_walk: cada passo para frente + cada passo de backtrack +
    cada salto da resposta de volta.

TTL
---
O TTL limita quantos saltos *para frente* a requisicao pode dar a partir da
origem. Cada salto para frente decrementa o TTL; ao chegar a zero a busca
para. O backtracking do passeio aleatorio nao consome TTL (e um retorno).
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field

from .network import Network

MESSAGE_TYPES = ("request", "backtrack", "response")


@dataclass
class SearchResult:
    algorithm: str
    origin: str
    resource: str
    ttl: int
    found: bool
    location: str | None
    path: list[str]
    nodes_involved: list[str]
    events: list[dict] = field(default_factory=list)

    @property
    def messages(self) -> int:
        """Numero total de mensagens trocadas (derivado dos eventos)."""
        return sum(1 for event in self.events if event["type"] in MESSAGE_TYPES)

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "origin": self.origin,
            "resource": self.resource,
            "ttl": self.ttl,
            "found": self.found,
            "location": self.location,
            "path": self.path,
            "messages": self.messages,
            "nodes_involved": self.nodes_involved,
            "nodes_involved_count": len(self.nodes_involved),
            "events": self.events,
        }


def _rng(seed: int | None) -> random.Random:
    """Cria um gerador. Sem seed -> nao deterministico (entropia do sistema)."""
    return random.Random(seed) if seed is not None else random.Random()


def flooding(
    network: Network,
    origin: str,
    resource: str,
    ttl: int,
    seed: int | None = None,
) -> SearchResult:
    """Busca por inundacao (flooding) limitada por TTL.

    A origem envia a requisicao a todos os vizinhos. Cada no que recebe
    repassa a todos os seus vizinhos ainda nao visitados, ate o TTL zerar.
    No instante em que a requisicao alcanca um no que possui o recurso, a
    inundacao e interrompida e a resposta volta pelo caminho de arvore ate
    a origem.
    """
    ttl = max(0, int(ttl))
    events: list[dict] = []
    involved: set[str] = {origin}

    # Recurso esta na propria origem.
    if resource in network.nodes[origin].resources:
        events.append({"type": "found", "node": origin, "resource": resource})
        return SearchResult(
            algorithm="flooding",
            origin=origin,
            resource=resource,
            ttl=ttl,
            found=True,
            location=origin,
            path=[origin],
            nodes_involved=[origin],
            events=events,
        )

    visited: set[str] = {origin}
    parent: dict[str, str] = {}
    queue: deque[tuple[str, int]] = deque()

    def expand(node_id: str, remaining: int) -> str | None:
        """Envia requisicoes aos vizinhos nao visitados do no.

        No instante em que um vizinho que possui o recurso e alcancado,
        devolve esse vizinho e a inundacao e encerrada imediatamente (nao
        envia mais requisicoes, nem para os outros ramos).
        """
        if remaining <= 0:
            return None
        for neighbor in sorted(network.nodes[node_id].neighbors):
            if neighbor in visited:
                continue
            visited.add(neighbor)
            parent[neighbor] = node_id
            involved.add(neighbor)
            events.append(
                {
                    "type": "request",
                    "from": node_id,
                    "to": neighbor,
                    "ttl": remaining - 1,
                }
            )
            if resource in network.nodes[neighbor].resources:
                return neighbor
            queue.append((neighbor, remaining - 1))
        return None

    found_node = expand(origin, ttl)
    while found_node is None and queue:
        node_id, remaining = queue.popleft()
        found_node = expand(node_id, remaining)

    if found_node is None:
        return SearchResult(
            algorithm="flooding",
            origin=origin,
            resource=resource,
            ttl=ttl,
            found=False,
            location=None,
            path=[],
            nodes_involved=sorted(involved),
            events=events,
        )

    # Resposta volta pela arvore de busca ate a origem.
    events.append({"type": "found", "node": found_node, "resource": resource})
    chain = [found_node]
    while chain[-1] != origin:
        chain.append(parent[chain[-1]])
    for child, ancestor in zip(chain, chain[1:]):
        events.append({"type": "response", "from": child, "to": ancestor})

    path = list(reversed(chain))
    return SearchResult(
        algorithm="flooding",
        origin=origin,
        resource=resource,
        ttl=ttl,
        found=True,
        location=found_node,
        path=path,
        nodes_involved=sorted(involved),
        events=events,
    )


def random_walk(
    network: Network,
    origin: str,
    resource: str,
    ttl: int,
    seed: int | None = None,
) -> SearchResult:
    """Passeio aleatorio com backtracking, limitado por TTL.

    A cada no escolhe-se *um* vizinho aleatorio ainda nao visitado e envia-se
    a requisicao apenas para ele. Se o no nao tiver o recurso e nao houver
    vizinho novo (ou o TTL acabou), o passeio volta (backtrack) para o no
    anterior e tenta outro vizinho. Nao e deterministico.
    """
    ttl = max(0, int(ttl))
    rng = _rng(seed)
    events: list[dict] = []
    involved: set[str] = {origin}

    # Recurso esta na propria origem.
    if resource in network.nodes[origin].resources:
        events.append({"type": "found", "node": origin, "resource": resource})
        return SearchResult(
            algorithm="random_walk",
            origin=origin,
            resource=resource,
            ttl=ttl,
            found=True,
            location=origin,
            path=[origin],
            nodes_involved=[origin],
            events=events,
        )

    visited: set[str] = {origin}
    path: list[str] = [origin]
    current = origin
    remaining = ttl
    found_node: str | None = None

    while True:
        if resource in network.nodes[current].resources:
            found_node = current
            break

        if remaining <= 0:
            break

        candidates = sorted(
            neighbor
            for neighbor in network.nodes[current].neighbors
            if neighbor not in visited
        )

        if candidates:
            rng.shuffle(candidates)
            nxt = candidates[0]
            visited.add(nxt)
            involved.add(nxt)
            events.append(
                {
                    "type": "request",
                    "from": current,
                    "to": nxt,
                    "ttl": remaining - 1,
                }
            )
            path.append(nxt)
            current = nxt
            remaining -= 1
        else:
            # Beco sem saida: volta para o no anterior (backtracking).
            if len(path) == 1:
                break
            previous = path[-2]
            events.append(
                {"type": "backtrack", "from": current, "to": previous, "ttl": remaining}
            )
            path.pop()
            current = previous

    if found_node is None:
        return SearchResult(
            algorithm="random_walk",
            origin=origin,
            resource=resource,
            ttl=ttl,
            found=False,
            location=None,
            path=path,
            nodes_involved=sorted(involved),
            events=events,
        )

    events.append({"type": "found", "node": found_node, "resource": resource})
    # Resposta volta pelo caminho percorrido ate a origem.
    for child, ancestor in zip(reversed(path), reversed(path[:-1])):
        events.append({"type": "response", "from": child, "to": ancestor})

    return SearchResult(
        algorithm="random_walk",
        origin=origin,
        resource=resource,
        ttl=ttl,
        found=True,
        location=found_node,
        path=path,
        nodes_involved=sorted(involved),
        events=events,
    )
