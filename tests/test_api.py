"""Testes da API web e do comando de terminal."""

import os

import pytest

from app import app
from cli import main as cli_main

CONFIGS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "configs")


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_lista_configs(client):
    names = [c["name"] for c in client.get("/api/configs").get_json()]
    assert "enunciado_12.txt" in names and "anel_12.json" in names


def test_config_invalida_retorna_erros(client):
    response = client.get("/api/config/invalida_demo.txt")
    assert response.status_code == 400
    assert len(response.get_json()["errors"]) >= 4


def test_regra_2_3_opcional(client):
    assert client.get("/api/config/enunciado_12.txt").status_code == 200
    assert client.get("/api/config/enunciado_12.txt?strict=1").status_code == 400


def test_upload(client):
    with open(os.path.join(CONFIGS, "enunciado_12.txt"), encoding="utf-8") as fh:
        content = fh.read()
    response = client.post("/api/upload", json={"filename": "x.txt", "content": content})
    assert response.status_code == 200
    assert len(response.get_json()["network"]["nodes"]) == 12


def test_busca_com_parametros_do_enunciado(client):
    network = client.get("/api/config/enunciado_12.txt").get_json()["network"]
    body = {"network": network, "node_id": "n1", "resource_id": "r25", "ttl": 3, "algo": "flooding"}
    result = client.post("/api/search", json=body).get_json()
    assert result["found"] and result["location"] == "n12"
    assert result["messages"] > 0 and result["nodes_involved_count"] > 0


def test_busca_com_algoritmo_invalido(client):
    network = client.get("/api/config/anel_12.json").get_json()["network"]
    body = {"network": network, "node_id": "n1", "resource_id": "r1", "ttl": 3, "algo": "x"}
    assert client.post("/api/search", json=body).status_code == 400


def test_cli_busca_direta(capsys):
    code = cli_main([os.path.join(CONFIGS, "enunciado_12.txt"), "n1", "r25", "3", "flooding"])
    output = capsys.readouterr().out
    assert code == 0
    assert "Total de mensagens" in output and "Nos envolvidos" in output


def test_cli_rede_invalida(capsys):
    assert cli_main([os.path.join(CONFIGS, "invalida_demo.txt")]) == 1
    assert "INVALIDA" in capsys.readouterr().out
