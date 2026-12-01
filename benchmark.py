"""Testes comparativos dos algoritmos de busca (Requisito 2 do enunciado).

Para cada rede valida em ``configs/``, cada algoritmo e cada TTL, executa
buscas de *todos* os nos de origem para *todos* os recursos que nao estao na
origem. O random walk, que e aleatorio, e repetido com varias seeds fixas
(resultado reproduzivel). Tambem mede a busca por um recurso inexistente,
que mostra o custo maximo de cada algoritmo.

Metrica principal: numero total de mensagens trocadas ate a localizacao do
recurso chegar a origem ou a busca terminar sem encontra-lo.

Saidas em ``resultados/``:
  * resultados.csv            - tabela completa (topologia x algoritmo x TTL)
  * resumo.md                 - tabelas prontas para os slides
  * mensagens_por_ttl.png     - mensagens medias x TTL, por topologia
  * sucesso_por_ttl.png       - taxa de sucesso x TTL, por topologia
  * comparacao_topologias.png - barras por topologia em um TTL fixo
  * recurso_inexistente.png   - custo de uma busca que nao encontra nada

Uso::

    python benchmark.py
    python benchmark.py --ttls 1 2 4 8 --seeds 10 --ttl-barras 6
"""

from __future__ import annotations

import argparse
import csv
import os
import time
from statistics import mean

from p2p.algorithms import ALGORITHMS, search
from p2p.network import Network
from p2p.parser import SUPPORTED_EXTENSIONS, load_config_file

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALGO_LABEL = {"flooding": "Flooding", "random_walk": "Random walk"}
ALGO_COLOR = {"flooding": "#2a6fdb", "random_walk": "#e07a10"}
MISSING = "__recurso_inexistente__"


def load_topologies(config_dir: str) -> dict[str, Network]:
    networks: dict[str, Network] = {}
    for filename in sorted(os.listdir(config_dir)):
        if not filename.lower().endswith(SUPPORTED_EXTENSIONS):
            continue
        path = os.path.join(config_dir, filename)
        try:
            network = Network.from_config(load_config_file(path))
        except Exception as exc:  # noqa: BLE001
            print(f"  ignorada {filename}: {exc}")
            continue
        errors = network.validate()
        if errors:
            print(f"  ignorada {filename}: invalida ({len(errors)} erro(s))")
            continue
        networks[os.path.splitext(filename)[0]] = network
    return networks


def run_case(network: Network, algo: str, ttl: int, seeds: list[int]) -> dict:
    """Roda todas as buscas de um caso (rede, algoritmo, TTL)."""
    runs = seeds if algo == "random_walk" else [None]
    messages, nodes, dups, found_msgs, successes, total = [], [], [], [], 0, 0

    for origin, node in network.nodes.items():
        for resource in network.all_resources():
            if resource in node.resources:
                continue  # busca trivial, nao troca mensagens
            for seed in runs:
                result = search(network, origin, resource, ttl, algo, seed=seed)
                total += 1
                messages.append(result.messages)
                nodes.append(len(result.nodes_involved))
                dups.append(result.duplicate_messages)
                if result.found:
                    successes += 1
                    found_msgs.append(result.messages)

    missing = [
        search(network, origin, MISSING, ttl, algo, seed=seed).messages
        for origin in network.nodes
        for seed in runs
    ]

    return {
        "buscas": total,
        "taxa_sucesso": successes / total if total else 0.0,
        "msgs_media": mean(messages) if messages else 0.0,
        "msgs_media_quando_acha": mean(found_msgs) if found_msgs else 0.0,
        "msgs_max": max(messages) if messages else 0,
        "nos_media": mean(nodes) if nodes else 0.0,
        "duplicadas_media": mean(dups) if dups else 0.0,
        "msgs_recurso_inexistente": mean(missing) if missing else 0.0,
    }


def describe(network: Network) -> str:
    degree = network.degree_stats()
    return (
        f"{len(network.nodes)} nos, {len(network.edges)} arestas, "
        f"grau {degree['min']}-{degree['max']} (media {degree['avg']})"
    )


def write_csv(rows: list[dict], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}
            )


def write_markdown(rows, networks, ttls, bar_ttl, seeds, path) -> None:
    lines = [
        "# Resultados dos testes comparativos",
        "",
        "Gerado por `python benchmark.py`. Cada linha e a media de buscas de "
        "todos os nos para todos os recursos que nao estao na origem. "
        f"O random walk foi repetido com {len(seeds)} seeds fixas.",
        "",
        "Mensagens = requisicoes (incluindo duplicadas no flooding) + "
        "backtracks (random walk) + saltos da resposta ate a origem.",
        "",
        "## Topologias",
        "",
        "| Topologia | Descricao |",
        "| --- | --- |",
    ]
    for name, network in networks.items():
        lines.append(f"| {name} | {describe(network)} |")

    lines += [
        "",
        f"## Comparacao com TTL = {bar_ttl}",
        "",
        "| Topologia | Algoritmo | Sucesso | Msgs (media) | Msgs quando acha | "
        "Nos envolvidos | Duplicadas | Msgs recurso inexistente |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        if row["ttl"] != bar_ttl:
            continue
        lines.append(
            f"| {row['topologia']} | {ALGO_LABEL[row['algoritmo']]} | "
            f"{row['taxa_sucesso']:.0%} | {row['msgs_media']:.1f} | "
            f"{row['msgs_media_quando_acha']:.1f} | {row['nos_media']:.1f} | "
            f"{row['duplicadas_media']:.1f} | {row['msgs_recurso_inexistente']:.1f} |"
        )

    for metric, title, fmt in (
        ("msgs_media", "Mensagens medias por TTL", "{:.1f}"),
        ("taxa_sucesso", "Taxa de sucesso por TTL", "{:.0%}"),
    ):
        lines += ["", f"## {title}", ""]
        lines.append("| Topologia | Algoritmo | " + " | ".join(f"TTL {t}" for t in ttls) + " |")
        lines.append("| --- | --- |" + " ---: |" * len(ttls))
        for name in networks:
            for algo in ALGORITHMS:
                values = [
                    fmt.format(r[metric])
                    for r in rows
                    if r["topologia"] == name and r["algoritmo"] == algo
                ]
                lines.append(f"| {name} | {ALGO_LABEL[algo]} | " + " | ".join(values) + " |")

    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def plot(rows, networks, ttls, bar_ttl, out_dir) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(networks)
    cols = 3
    grid_rows = (len(names) + cols - 1) // cols
    created = []

    def series(name, algo, metric):
        return [
            r[metric] for r in rows if r["topologia"] == name and r["algoritmo"] == algo
        ]

    for metric, ylabel, filename, percent in (
        ("msgs_media", "Mensagens (media)", "mensagens_por_ttl.png", False),
        ("taxa_sucesso", "Taxa de sucesso", "sucesso_por_ttl.png", True),
        ("msgs_recurso_inexistente", "Mensagens (recurso inexistente)",
         "recurso_inexistente.png", False),
    ):
        fig, axes = plt.subplots(
            grid_rows, cols, figsize=(5 * cols, 3.6 * grid_rows), squeeze=False
        )
        for ax, name in zip(axes.flat, names):
            for algo in ALGORITHMS:
                values = series(name, algo, metric)
                if percent:
                    values = [v * 100 for v in values]
                ax.plot(ttls, values, marker="o", linewidth=2,
                        color=ALGO_COLOR[algo], label=ALGO_LABEL[algo])
            ax.set_title(f"{name}\n{describe(networks[name])}", fontsize=9)
            ax.set_xlabel("TTL")
            ax.set_ylabel(ylabel + (" (%)" if percent else ""))
            ax.set_xticks(ttls)
            ax.grid(alpha=0.3)
            if percent:
                ax.set_ylim(-3, 103)
        for ax in list(axes.flat)[len(names):]:
            ax.axis("off")
        axes.flat[0].legend()
        fig.tight_layout()
        path = os.path.join(out_dir, filename)
        fig.savefig(path, dpi=200)
        plt.close(fig)
        created.append(path)

    # Barras por topologia num TTL fixo.
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    width = 0.38
    positions = range(len(names))
    for i, algo in enumerate(ALGORITHMS):
        msgs = [
            next(r["msgs_media"] for r in rows if r["topologia"] == n
                 and r["algoritmo"] == algo and r["ttl"] == bar_ttl)
            for n in names
        ]
        rate = [
            100 * next(r["taxa_sucesso"] for r in rows if r["topologia"] == n
                       and r["algoritmo"] == algo and r["ttl"] == bar_ttl)
            for n in names
        ]
        offset = [p + (i - 0.5) * width for p in positions]
        bars = ax1.bar(offset, msgs, width, color=ALGO_COLOR[algo], label=ALGO_LABEL[algo])
        ax1.bar_label(bars, fmt="%.1f", fontsize=8)
        bars = ax2.bar(offset, rate, width, color=ALGO_COLOR[algo], label=ALGO_LABEL[algo])
        ax2.bar_label(bars, fmt="%.0f%%", fontsize=8)
    for ax, title in ((ax1, "Mensagens medias"), (ax2, "Taxa de sucesso (%)")):
        ax.set_xticks(list(positions))
        ax.set_xticklabels(names, rotation=20, ha="right")
        ax.set_title(f"{title} - TTL {bar_ttl}")
        ax.grid(axis="y", alpha=0.3)
        ax.legend()
    ax2.set_ylim(0, 110)
    fig.tight_layout()
    path = os.path.join(out_dir, "comparacao_topologias.png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    created.append(path)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--configs", default=os.path.join(BASE_DIR, "configs"))
    parser.add_argument("--saida", default=os.path.join(BASE_DIR, "resultados"))
    parser.add_argument("--ttls", type=int, nargs="+", default=[1, 2, 3, 4, 6, 8, 12])
    parser.add_argument("--seeds", type=int, default=10,
                        help="repeticoes do random walk (seeds 1..N)")
    parser.add_argument("--ttl-barras", type=int, default=4, dest="bar_ttl",
                        help="TTL usado no grafico de barras e na tabela principal")
    parser.add_argument("--sem-graficos", action="store_true")
    args = parser.parse_args()

    ttls = sorted(set(args.ttls))
    if args.bar_ttl not in ttls:
        ttls = sorted(set(ttls) | {args.bar_ttl})
    seeds = list(range(1, args.seeds + 1))
    os.makedirs(args.saida, exist_ok=True)

    print("Carregando topologias...")
    networks = load_topologies(args.configs)
    if not networks:
        raise SystemExit("Nenhuma rede valida encontrada.")

    rows: list[dict] = []
    start = time.perf_counter()
    for name, network in networks.items():
        print(f"- {name}: {describe(network)}")
        for algo in ALGORITHMS:
            for ttl in ttls:
                stats = run_case(network, algo, ttl, seeds)
                rows.append({"topologia": name, "algoritmo": algo, "ttl": ttl, **stats})
    print(f"Concluido em {time.perf_counter() - start:.1f}s.")

    csv_path = os.path.join(args.saida, "resultados.csv")
    md_path = os.path.join(args.saida, "resumo.md")
    write_csv(rows, csv_path)
    write_markdown(rows, networks, ttls, args.bar_ttl, seeds, md_path)
    print(f"Tabelas: {csv_path}\n         {md_path}")
    if not args.sem_graficos:
        for path in plot(rows, networks, ttls, args.bar_ttl, args.saida):
            print(f"Grafico: {path}")


if __name__ == "__main__":
    main()
