"""Validacoes do Requisito II e leitura dos arquivos de configuracao."""

import os

import pytest

from p2p.network import Network
from p2p.parser import load_config_file, normalize_config, parse_config_text, parse_txt

CONFIGS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "configs")

BASE_TXT = """num_nodes: 4
min_neighbors: 2
max_neighbors: 4
resources:
    n1: r1, r2
    n2: r3
    n3: r4
    n4: r5
edges:
    n1, n2
    n2, n3
    n3, n4
    n4, n1
"""


def net_from_txt(text: str, strict: bool = False) -> Network:
    return Network.from_config(normalize_config(parse_txt(text)), strict_degree_rule=strict)


def test_rede_valida_no_formato_do_enunciado():
    network = net_from_txt(BASE_TXT)
    assert network.validate() == []
    assert network.nodes["n1"].resources == ["r1", "r2"]
    assert network.nodes["n1"].neighbors == {"n2", "n4"}


def test_rede_particionada():
    # Sobram so n1-n2 e n3-n4: duas ilhas.
    text = BASE_TXT.replace("min_neighbors: 2", "min_neighbors: 1")
    text = text.replace("    n2, n3\n", "").replace("    n4, n1\n", "")
    errors = net_from_txt(text).validate()
    assert any("particionada" in e for e in errors)


def test_limite_minimo_de_vizinhos():
    text = BASE_TXT.replace("min_neighbors: 2", "min_neighbors: 3")
    errors = net_from_txt(text).validate()
    assert any("abaixo do minimo" in e for e in errors)


def test_limite_maximo_de_vizinhos():
    text = BASE_TXT.replace("max_neighbors: 4", "max_neighbors: 2") + "    n1, n3\n"
    errors = net_from_txt(text).validate()
    assert any("acima do maximo" in e for e in errors)


def test_no_sem_recursos():
    text = BASE_TXT.replace("n4: r5", "n4:")
    errors = net_from_txt(text).validate()
    assert any("n4" in e and "nao possui recursos" in e for e in errors)


def test_auto_aresta_e_detectada():
    errors = net_from_txt(BASE_TXT + "    n2, n2\n").validate()
    assert any("para ele mesmo" in e for e in errors)


def test_max_do_arquivo_e_respeitado_sem_regra_2_3():
    # O exemplo do enunciado usa max_neighbors: 4 e deve ser aceito.
    assert net_from_txt(BASE_TXT).validate() == []


def test_regra_opcional_2_3():
    errors = net_from_txt(BASE_TXT, strict=True).validate()
    assert any("Regra 2-3" in e for e in errors)


def test_recurso_replicado_e_permitido_com_aviso():
    network = net_from_txt(BASE_TXT.replace("n2: r3", "n2: r1"))
    assert network.validate() == []
    assert network.find_resource("r1") == ["n1", "n2"]
    assert any("replicado" in w for w in network.warnings())


def test_aresta_repetida_vira_aviso():
    network = net_from_txt(BASE_TXT + "    n2, n1\n")
    assert network.validate() == []
    assert any("repetida" in w for w in network.warnings())


def test_num_nodes_incoerente():
    errors = net_from_txt(BASE_TXT.replace("num_nodes: 4", "num_nodes: 5")).validate()
    assert any("num_nodes" in e for e in errors)


def test_aresta_mal_formada():
    with pytest.raises(ValueError):
        normalize_config(parse_txt(BASE_TXT + "    n1\n"))


def test_json_e_yaml_equivalentes():
    as_json = parse_config_text(
        '{"num_nodes": 3, "min_neighbors": 2, "max_neighbors": 2,'
        ' "resources": {"a": "r1", "b": ["r2"], "c": "r3"},'
        ' "edges": [["a", "b"], ["b", "c"], ["c", "a"]]}',
        "rede.json",
    )
    as_yaml = parse_config_text(
        "num_nodes: 3\nmin_neighbors: 2\nmax_neighbors: 2\n"
        "resources:\n  a: r1\n  b: [r2]\n  c: r3\n"
        "edges:\n  - a, b\n  - [b, c]\n  - [c, a]\n",
        "rede.yaml",
    )
    assert as_json == as_yaml
    assert Network.from_config(as_json).validate() == []


def test_extensao_nao_suportada():
    with pytest.raises(ValueError):
        parse_config_text("x", "rede.csv")


@pytest.mark.parametrize(
    "filename",
    sorted(f for f in os.listdir(CONFIGS) if not f.startswith("invalida")),
)
def test_configs_de_exemplo_sao_validas(filename):
    network = Network.from_config(load_config_file(os.path.join(CONFIGS, filename)))
    assert network.validate() == []


def test_config_invalida_de_demonstracao():
    network = Network.from_config(load_config_file(os.path.join(CONFIGS, "invalida_demo.txt")))
    errors = " ".join(network.validate())
    for expected in ("para ele mesmo", "nao possui recursos", "particionada", "acima do maximo"):
        assert expected in errors
