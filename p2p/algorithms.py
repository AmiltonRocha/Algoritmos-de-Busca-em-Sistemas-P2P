"""Algoritmos de busca: flooding e random walk com backtracking.

Cada busca devolve um ``SearchResult`` contendo o resumo (mensagens, nos
envolvidos, se encontrou e onde) e uma lista de *eventos* que a interface
usa para animar a busca passo a passo.

Convencao de contagem de mensagens
----------------------------------
Uma mensagem = uma transmissao de requisicao/resposta por uma aresta.
  * flooding: cada repasse da requisicao (inclusive as que chegam a um no
    que ja tinha recebido a busca e sao descartadas -- as "duplicadas") +
    cada salto da resposta de volta, ate a origem receber a localizacao.
  * random_walk: cada passo para frente + cada passo de backtrack +
    cada salto da resposta de volta.

TTL
---
O TTL limita quantos saltos *para frente* a requisicao pode dar a partir da
origem. Cada salto para frente decrementa o TTL; ao chegar a zero a busca
para. O backtracking do passeio aleatorio nao consome TTL (e um retorno).

Nao ha cache: nenhum no guarda a localizacao de recursos entre buscas.
Cada busca e independente das anteriores.
"""

from __future__ import annotations

import random
import re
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

    @property
    def duplicate_messages(self) -> int:
        """Requisicoes que chegaram a um no que ja tinha visto a busca."""
        return sum(1 for event in self.events if event.get("duplicate"))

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
            "duplicate_messages": self.duplicate_messages,
            "nodes_involved": self.nodes_involved,
            "nodes_involved_count": len(self.nodes_involved),
            "events": self.events,
        }


def _natural(node_id: str):
    """Ordena n2 antes de n10."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", node_id)]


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

    Simulacao em rodadas sincronas (cada mensagem leva uma rodada para
    atravessar uma aresta), como numa rede real:

      * a origem envia a requisicao a todos os vizinhos;
      * um no que recebe a requisicao pela *primeira vez* e nao tem o recurso
        repassa a todos os vizinhos, exceto a quem lhe enviou, se ainda houver
        TTL;
      * um no que recebe a mesma requisicao de novo (ja a viu por outro
        caminho) a descarta -- mas essa mensagem duplicada foi trocada e
        conta no total;
      * um no que possui o recurso nao repassa: envia a resposta de volta,
        salto a salto, pelo caminho por onde a requisicao chegou;
      * a busca termina quando a primeira resposta chega a origem (todas as
        mensagens enviadas ate esse instante sao contadas) ou quando nao ha
        mais mensagens circulando (recurso nao encontrado).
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

    seen: set[str] = {origin}  # nos que ja processaram a requisicao
    parent: dict[str, str] = {}
    # Mensagens em transito: (de, para, ttl_restante_ao_chegar)
    requests: list[tuple[str, str, int]] = []
    # Respostas em transito: (de, para, no_que_tem_o_recurso)
    responses: list[tuple[str, str, str]] = []

    if ttl > 0:
        for neighbor in sorted(network.nodes[origin].neighbors):
            requests.append((origin, neighbor, ttl - 1))

    answered_by: str | None = None
    step = 0
    while (requests or responses) and answered_by is None:
        step += 1
        next_requests: list[tuple[str, str, int]] = []
        next_responses: list[tuple[str, str, str]] = []

        # Respostas que chegam nesta rodada.
        for sender, receiver, holder in responses:
            events.append(
                {"type": "response", "from": sender, "to": receiver, "step": step}
            )
            if receiver == origin:
                if answered_by is None:
                    answered_by = holder
            else:
                next_responses.append((receiver, parent[receiver], holder))

        # Requisicoes que chegam nesta rodada.
        for sender, receiver, remaining in requests:
            involved.add(receiver)
            if receiver in seen:
                events.append(
                    {
                        "type": "request",
                        "from": sender,
                        "to": receiver,
                        "ttl": remaining,
                        "duplicate": True,
                        "step": step,
                    }
                )
                continue

            seen.add(receiver)
            parent[receiver] = sender
            events.append(
                {
                    "type": "request",
                    "from": sender,
                    "to": receiver,
                    "ttl": remaining,
                    "step": step,
                }
            )

            if resource in network.nodes[receiver].resources:
                events.append(
                    {"type": "found", "node": receiver, "resource": resource}
                )
                next_responses.append((receiver, sender, receiver))
                continue

            if remaining > 0:
                for neighbor in sorted(network.nodes[receiver].neighbors):
                    if neighbor != sender:
                        next_requests.append((receiver, neighbor, remaining - 1))

        requests = next_requests
        responses = next_responses

    if answered_by is None:
        return SearchResult(
            algorithm="flooding",
            origin=origin,
            resource=resource,
            ttl=ttl,
            found=False,
            location=None,
            path=[],
            nodes_involved=sorted(involved, key=_natural),
            events=events,
        )

    chain = [answered_by]
    while chain[-1] != origin:
        chain.append(parent[chain[-1]])
    return SearchResult(
        algorithm="flooding",
        origin=origin,
        resource=resource,
        ttl=ttl,
        found=True,
        location=answered_by,
        path=list(reversed(chain)),
        nodes_involved=sorted(involved, key=_natural),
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
            nodes_involved=sorted(involved, key=_natural),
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
        nodes_involved=sorted(involved, key=_natural),
        events=events,
    )


ALGORITHMS = {
    "flooding": flooding,
    "random_walk": random_walk,
}


def search(
    network: Network,
    node_id: str,
    resource_id: str,
    ttl: int,
    algo: str,
    seed: int | None = None,
) -> SearchResult:
    """Ponto de entrada unico de busca, com os parametros do enunciado.

    Valida os parametros e despacha para o algoritmo escolhido.
    """
    if algo not in ALGORITHMS:
        raise ValueError(
            f"Algoritmo desconhecido: '{algo}'. "
            f"Use um de: {', '.join(ALGORITHMS)}."
        )
    if node_id not in network.nodes:
        raise ValueError(f"No de origem '{node_id}' nao existe na rede.")
    try:
        ttl = int(ttl)
    except (TypeError, ValueError):
        raise ValueError(f"TTL invalido: {ttl!r} (use um inteiro >= 0).") from None
    if ttl < 0:
        raise ValueError("TTL deve ser maior ou igual a zero.")
    return ALGORITHMS[algo](network, node_id, resource_id, ttl, seed=seed)