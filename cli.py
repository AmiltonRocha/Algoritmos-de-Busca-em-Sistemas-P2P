"""Uso do simulador pelo terminal (sem interface web).

Exemplos::

    # valida a rede e abre o modo interativo de buscas
    python cli.py configs/enunciado_12.txt

    # uma busca direta: node_id resource_id ttl algo
    python cli.py configs/enunciado_12.txt n1 r25 4 flooding
    python cli.py configs/enunciado_12.txt n1 r25 4 random_walk --seed 3 --detalhes

Algoritmos: flooding, random_walk.
"""

from __future__ import annotations

import argparse
import sys

from p2p.algorithms import ALGORITHMS, SearchResult, search
from p2p.network import Network
from p2p.parser import load_config_file


def load_network(path: str, strict: bool) -> Network | None:
    try:
        config = load_config_file(path)
        network = Network.from_config(config, strict_degree_rule=strict)
    except Exception as exc:  # noqa: BLE001
        print(f"ERRO ao ler '{path}': {exc}")
        return None

    errors = network.validate()
    if errors:
        print(f"Rede INVALIDA ({len(errors)} problema(s)):")
        for error in errors:
            print(f"  - {error}")
        return None

    degree = network.degree_stats()
    print(
        f"Rede valida: {len(network.nodes)} nos, {len(network.edges)} arestas, "
        f"{len(network.all_resources())} recursos, vizinhos min/med/max = "
        f"{degree['min']}/{degree['avg']}/{degree['max']} "
        f"(limites do arquivo: {network.min_neighbors}..{network.max_neighbors})."
    )
    for warning in network.warnings():
        print(f"  aviso: {warning}")
    return network


def print_result(result: SearchResult, details: bool) -> None:
    if details:
        for event in result.events:
            kind = event["type"]
            if kind == "found":
                print(f"    [OK]   recurso em {event['node']}")
            elif kind == "request":
                tag = "DUP " if event.get("duplicate") else "REQ "
                print(f"    [{tag}] {event['from']} -> {event['to']} (ttl {event['ttl']})")
            elif kind == "backtrack":
                print(f"    [BACK] {event['from']} -> {event['to']}")
            else:
                print(f"    [RESP] {event['from']} -> {event['to']}")

    status = f"ENCONTRADO em {result.location}" if result.found else "NAO encontrado"
    print(f"  {result.algorithm} | origem {result.origin} | recurso {result.resource} | TTL {result.ttl}")
    print(f"  Resultado ............ {status}")
    if result.found:
        print(f"  Caminho .............. {' -> '.join(result.path)}")
    print(f"  Total de mensagens ... {result.messages}"
          + (f" ({result.duplicate_messages} duplicadas)" if result.duplicate_messages else ""))
    print(f"  Nos envolvidos ....... {len(result.nodes_involved)} "
          f"({', '.join(result.nodes_involved)})")


def run_one(network: Network, node_id, resource_id, ttl, algo, seed, details) -> bool:
    try:
        result = search(network, node_id, resource_id, ttl, algo, seed=seed)
    except ValueError as exc:
        print(f"ERRO: {exc}")
        return False
    print_result(result, details)
    return True


def interactive(network: Network, details: bool) -> None:
    print("\nModo interativo. Digite: <node_id> <resource_id> <ttl> <algo> [seed]")
    print(f"Algoritmos: {', '.join(ALGORITHMS)}. Digite 'sair' para encerrar.")
    while True:
        try:
            line = input("busca> ").replace("﻿", "").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line.lower() in ("sair", "exit", "quit"):
            return
        parts = line.split()
        if len(parts) not in (4, 5):
            print("Use: <node_id> <resource_id> <ttl> <algo> [seed]")
            continue
        seed = int(parts[4]) if len(parts) == 5 and parts[4].lstrip("-").isdigit() else None
        run_one(network, parts[0], parts[1], parts[2], parts[3], seed, details)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Busca em redes P2P nao estruturadas.")
    parser.add_argument("config", help="arquivo .txt, .json, .yaml ou .yml")
    parser.add_argument("node_id", nargs="?", help="no que inicia a busca")
    parser.add_argument("resource_id", nargs="?", help="recurso procurado")
    parser.add_argument("ttl", nargs="?", help="TTL da busca")
    parser.add_argument("algo", nargs="?", choices=list(ALGORITHMS), help="algoritmo")
    parser.add_argument("--seed", type=int, default=None, help="seed do random walk")
    parser.add_argument("--regra-2-3", action="store_true", dest="strict",
                        help="exige tambem a regra opcional de 2 a 3 vizinhos")
    parser.add_argument("--detalhes", action="store_true",
                        help="lista cada mensagem trocada")
    args = parser.parse_args(argv)

    network = load_network(args.config, args.strict)
    if network is None:
        return 1

    search_args = [args.node_id, args.resource_id, args.ttl, args.algo]
    if all(value is None for value in search_args):
        interactive(network, args.detalhes)
        return 0
    if any(value is None for value in search_args):
        parser.error("informe os quatro parametros: node_id resource_id ttl algo")

    ok = run_one(network, args.node_id, args.resource_id, args.ttl, args.algo,
                 args.seed, args.detalhes)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
