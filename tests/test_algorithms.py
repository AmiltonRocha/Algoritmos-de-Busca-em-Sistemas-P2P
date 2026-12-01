"""Comportamento e contagem de mensagens dos algoritmos de busca."""

import pytest

from p2p.algorithms import flooding, random_walk, search
from p2p.network import Network


def make(edges, resources):
    nodes = sorted({n for e in edges for n in e} | set(resources))
    return Network.from_config(
        {
            "num_nodes": len(nodes),
            "min_neighbors": 1,
            "max_neighbors": len(nodes) - 1,
            "nodes": [{"id": n, "resources": resources.get(n, [f"x_{n}"])} for n in nodes],
            "edges": edges,
        }
    )


# Linha a - b - c - d (sem ciclos).
LINE = make([["a", "b"], ["b", "c"], ["c", "d"]], {"d": ["alvo"]})
# Triangulo a, b, c com d pendurado em c.
TRIANGLE = make([["a", "b"], ["b", "c"], ["c", "a"], ["c", "d"]], {"d": ["alvo"]})


def test_flooding_em_linha_conta_ida_e_volta():
    result = flooding(LINE, "a", "alvo", ttl=5)
    assert result.found and result.location == "d"
    assert result.path == ["a", "b", "c", "d"]
    assert result.messages == 6  # 3 requisicoes + 3 respostas
    assert result.duplicate_messages == 0
    assert result.nodes_involved == ["a", "b", "c", "d"]


def test_flooding_ttl_insuficiente_nao_encontra():
    result = flooding(LINE, "a", "alvo", ttl=2)
    assert not result.found
    assert result.messages == 2
    assert result.nodes_involved == ["a", "b", "c"]


def test_flooding_ttl_zero_nao_envia_nada():
    result = flooding(LINE, "a", "alvo", ttl=0)
    assert not result.found and result.messages == 0


def test_flooding_conta_mensagens_duplicadas_em_ciclos():
    # a envia para b e c; b e c repassam um para o outro (2 duplicadas).
    result = flooding(TRIANGLE, "a", "inexistente", ttl=5)
    assert not result.found
    assert result.duplicate_messages >= 2
    requests = [e for e in result.events if e["type"] == "request"]
    assert len(requests) == result.messages


def test_flooding_recurso_na_origem():
    result = flooding(LINE, "d", "alvo", ttl=3)
    assert result.found and result.messages == 0 and result.path == ["d"]


def test_flooding_para_quando_resposta_chega():
    # Rede em estrela: o recurso esta num vizinho direto da origem.
    star = make([["o", "a"], ["o", "b"], ["a", "x"], ["b", "y"]], {"a": ["alvo"]})
    result = flooding(star, "o", "alvo", ttl=5)
    assert result.found and result.location == "a"
    assert result.path == ["o", "a"]
    # rodada 1: o->a, o->b ; rodada 2: resposta a->o e b->y (ja em transito)
    assert result.messages == 4


def test_random_walk_reprodutivel_com_seed():
    first = random_walk(TRIANGLE, "a", "alvo", ttl=5, seed=7)
    second = random_walk(TRIANGLE, "a", "alvo", ttl=5, seed=7)
    assert first.to_dict() == second.to_dict()


def test_random_walk_em_linha():
    result = random_walk(LINE, "a", "alvo", ttl=5, seed=1)
    assert result.found and result.path == ["a", "b", "c", "d"]
    assert result.messages == 6


def test_random_walk_respeita_ttl():
    result = random_walk(LINE, "a", "alvo", ttl=2, seed=1)
    assert not result.found
    forward = [e for e in result.events if e["type"] == "request"]
    assert len(forward) <= 2


def test_random_walk_faz_backtrack_em_beco_sem_saida():
    # De a: ramo b (beco) ou ramo c -> d. Com alguma seed ele entra no beco.
    tree = make([["a", "b"], ["a", "c"], ["c", "d"]], {"d": ["alvo"]})
    kinds = set()
    for seed in range(20):
        result = random_walk(tree, "a", "alvo", ttl=10, seed=seed)
        assert result.found
        kinds.update(e["type"] for e in result.events)
    assert "backtrack" in kinds


def test_contagem_bate_com_eventos():
    for algo in ("flooding", "random_walk"):
        result = search(TRIANGLE, "a", "alvo", 4, algo, seed=3)
        counted = sum(1 for e in result.events if e["type"] in ("request", "backtrack", "response"))
        assert result.messages == counted


@pytest.mark.parametrize(
    "args",
    [
        ("zz", "alvo", 3, "flooding"),
        ("a", "alvo", -1, "flooding"),
        ("a", "alvo", "abc", "flooding"),
        ("a", "alvo", 3, "informed_flooding"),
    ],
)
def test_parametros_invalidos(args):
    with pytest.raises(ValueError):
        search(LINE, *args)
