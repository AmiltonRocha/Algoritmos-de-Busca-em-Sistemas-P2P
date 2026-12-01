"""Servidor web (Flask) do simulador P2P.

Serve a interface de apresentacao e expoe uma pequena API JSON:

  GET  /                      -> interface
  GET  /api/configs           -> lista de configuracoes disponiveis
  GET  /api/config/<nome>     -> carrega e valida uma configuracao (?strict=1)
  POST /api/upload            -> valida um arquivo enviado pela interface
  POST /api/generate          -> gera uma rede aleatoria valida
  POST /api/search            -> executa uma busca e devolve o resultado

``strict`` liga a regra opcional de 2 a 3 vizinhos por no.
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request

from p2p.algorithms import search
from p2p.generator import generate_network
from p2p.network import Network
from p2p.parser import SUPPORTED_EXTENSIONS, load_config_file, parse_config_text

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(BASE_DIR, "configs")

app = Flask(__name__)


def _truthy(value) -> bool:
    return str(value).strip().lower() in ("1", "true", "sim", "yes", "on")


def _config_paths() -> dict[str, str]:
    """Mapeia nome amigavel -> caminho absoluto dos arquivos de configuracao."""
    paths: dict[str, str] = {}
    if not os.path.isdir(CONFIG_DIR):
        return paths
    for filename in sorted(os.listdir(CONFIG_DIR)):
        if filename.lower().endswith(SUPPORTED_EXTENSIONS):
            paths[filename] = os.path.join(CONFIG_DIR, filename)
    return paths


def _network_response(config: dict, name: str, strict: bool):
    """Monta a rede, valida e devolve a resposta JSON padrao."""
    try:
        network = Network.from_config(config, strict_degree_rule=strict)
    except Exception as exc:  # noqa: BLE001 - devolve erro legivel para a UI
        return jsonify({"error": f"Rede invalida: {exc}"}), 400

    errors = network.validate()
    if errors:
        return jsonify({"error": "Rede invalida.", "errors": errors}), 400

    return jsonify(
        {
            "name": name,
            "network": network.to_dict(),
            "errors": [],
            "warnings": network.warnings(),
            "degree": network.degree_stats(),
        }
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/configs")
def api_configs():
    return jsonify(
        [
            {
                "name": name,
                "label": os.path.splitext(name)[0].replace("_", " ").title(),
            }
            for name in _config_paths()
        ]
    )


@app.route("/api/config/<path:name>")
def api_config(name: str):
    # Evita path traversal: aceita apenas nomes de arquivo simples.
    safe_name = os.path.basename(name)
    paths = _config_paths()
    if safe_name not in paths:
        return jsonify({"error": f"Configuracao '{safe_name}' nao encontrada."}), 404

    try:
        config = load_config_file(paths[safe_name])
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Falha ao ler arquivo: {exc}"}), 400

    return _network_response(config, safe_name, _truthy(request.args.get("strict")))


@app.route("/api/upload", methods=["POST"])
def api_upload():
    body = request.get_json(silent=True) or {}
    filename = os.path.basename(str(body.get("filename", "")))
    content = body.get("content")
    if not filename or not isinstance(content, str):
        return jsonify({"error": "Envie 'filename' e 'content'."}), 400
    try:
        config = parse_config_text(content, filename)
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Falha ao ler arquivo: {exc}"}), 400
    return _network_response(config, filename, _truthy(body.get("strict")))


@app.route("/api/generate", methods=["POST"])
def api_generate():
    body = request.get_json(silent=True) or {}
    strict = _truthy(body.get("strict"))
    try:
        config = generate_network(
            num_nodes=int(body.get("num_nodes", 12)),
            min_neighbors=int(body.get("min_neighbors", 2)),
            max_neighbors=int(body.get("max_neighbors", 3)),
            num_resources=body.get("num_resources"),
            seed=body.get("seed"),
            strict_degree_rule=strict,
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 400

    return _network_response(config, "gerada", strict)


@app.route("/api/search", methods=["POST"])
def api_search():
    body = request.get_json(silent=True) or {}
    config = body.get("network")
    if not config:
        return jsonify({"error": "Nenhuma rede carregada."}), 400

    try:
        network = Network.from_config(
            config, strict_degree_rule=_truthy(body.get("strict"))
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Rede invalida: {exc}"}), 400

    errors = network.validate()
    if errors:
        return jsonify({"error": "Rede invalida.", "errors": errors}), 400

    # Aceita os nomes do enunciado (algo) e o nome antigo (algorithm).
    algo = str(body.get("algo", body.get("algorithm", "flooding"))).strip()
    seed = body.get("seed")
    try:
        result = search(
            network,
            node_id=str(body.get("node_id", "")).strip(),
            resource_id=str(body.get("resource_id", "")).strip(),
            ttl=body.get("ttl", 5),
            algo=algo,
            seed=int(seed) if seed not in (None, "") else None,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(result.to_dict())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
