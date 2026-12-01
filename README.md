# Simulador de Busca em Redes P2P

Implementação do **Trabalho 7 — Algoritmos de Busca em Sistemas P2P**
(Computação Distribuída — Prof. Nabor C. Mendonça).

O programa lê um arquivo de configuração, monta uma rede P2P não estruturada,
valida a rede e permite executar buscas por recursos com **dois algoritmos**:

- **Flooding** (inundação)
- **Random Walk com backtracking** (passeio aleatório não determinístico)

> **Sem cache.** Conforme orientação do professor, este trabalho **não** usa
> cache: nenhum nó guarda a localização de recursos entre buscas, e cada busca
> é independente das anteriores. Por isso as variantes "informadas"
> (`informed_flooding` e `informed_random_walk`) não fazem parte do escopo.

Há três formas de usar:

| Forma | Para quê |
| --- | --- |
| Interface web (`app.py`) | Demonstração ao vivo, com grafo animado. |
| Terminal (`cli.py`) | Busca com os parâmetros exatos do enunciado. |
| Testes comparativos (`benchmark.py`) | Tabelas e gráficos para os slides. |

---

## 1. Instalação

Pré-requisitos: Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Interface web

```bash
python app.py
```

Abra `http://127.0.0.1:5000`. A rede do exemplo do enunciado (`enunciado_12.txt`)
já abre carregada.

1. **Rede** — escolha uma configuração e clique em **Carregar configuração**, ou
   use **Abrir arquivo** para enviar o seu próprio `.txt`, `.json` ou `.yaml`.
   A configuração **Invalida Demo** mostra todas as validações falhando.
2. **Gerar rede aleatória** (opcional) — cria outra topologia com o número de
   nós e os limites de vizinhos escolhidos.
3. **Busca** — escolha nó de origem (`node_id`), recurso (`resource_id`),
   algoritmo (`algo`), **TTL** e, se quiser, uma **Seed** para repetir um passeio.
4. A animação mostra: origem (azul), visitados (roxo), encontrado (verde),
   requisição (azul), **duplicada descartada (vermelho)**, backtrack (âmbar) e
   resposta (verde). O painel direito mostra **mensagens trocadas**, **nós
   envolvidos**, duplicadas, localização e caminho.
5. Controles: ⏸/▶ pausa/continua (ao terminar, ▶ faz nova busca), ⟲ reinicia,
   **Passo a passo** avança uma mensagem por clique.

## 3. Terminal

```bash
# valida a rede e abre o modo interativo (digite: n1 r25 4 flooding)
python cli.py configs/enunciado_12.txt

# busca direta: node_id resource_id ttl algo
python cli.py configs/enunciado_12.txt n1 r17 3 flooding
python cli.py configs/enunciado_12.txt n1 r17 3 random_walk --seed 5 --detalhes
```

Saída de exemplo:

```text
Rede valida: 12 nos, 19 arestas, 25 recursos, vizinhos min/med/max = 3/3.17/4 (limites do arquivo: 2..4).
  flooding | origem n1 | recurso r17 | TTL 3
  Resultado ............ ENCONTRADO em n8
  Caminho .............. n1 -> n7 -> n8
  Total de mensagens ... 27 (14 duplicadas)
  Nos envolvidos ....... 12 (n1, n2, n3, n4, n5, n6, n7, n8, n9, n10, n11, n12)
```

`--detalhes` lista cada mensagem; `--regra-2-3` liga a regra opcional (seção 5).

## 4. Formato do arquivo de configuração

Aceita o **texto simples do enunciado**, **JSON** ou **YAML**; tudo é convertido
para o mesmo formato interno.

```text
num_nodes: 12
min_neighbors: 2
max_neighbors: 4
resources:
    n1: r1, r2, r3
    n2: r4, r5
edges:
    n1, n2
    n1, n3
```

```yaml
num_nodes: 12
min_neighbors: 2
max_neighbors: 4
resources:
  n1: [r1, r2, r3]
  n2: [r4, r5]
edges:
  - [n1, n2]
  - n1, n3
```

```json
{
  "num_nodes": 12, "min_neighbors": 2, "max_neighbors": 4,
  "nodes": [{ "id": "n1", "resources": ["r1", "r2", "r3"] }],
  "edges": [["n1", "n2"], ["n1", "n3"]]
}
```

O formato JSON também aceita `"resources": {"n1": ["r1", "r2"]}`, como no YAML.

## 5. Validações (Requisito II)

Toda rede (de arquivo, enviada ou gerada) passa por `Network.validate()`. Se
alguma regra falhar, a rede é recusada e todos os problemas são listados:

1. **Rede não particionada** — existe caminho entre qualquer par de nós (BFS).
2. **Vizinhos por nó** — o grau de cada nó fica entre `min_neighbors` e
   `max_neighbors` **lidos do arquivo**.
3. **Nenhum nó sem recursos.**
4. **Nenhuma aresta de um nó para ele mesmo** (detectada na leitura do arquivo).
5. Extras: `num_nodes` igual ao número de nós encontrados, `min <= max` e
   arestas bem formadas (dois nós).

Avisos que **não** impedem o uso: aresta repetida (ignorada), recurso
replicado em mais de um nó (permitido) e `max_neighbors` maior que
`num_nodes - 1`.

**Regra opcional de 2 a 3 vizinhos.** Desligada por padrão. Quando ligada
(caixa na interface, `--regra-2-3` no terminal ou `"strict": true` na API),
exige também `min_neighbors >= 2` e `max_neighbors <= 3`.

## 6. Algoritmos e contagem de mensagens

Parâmetros de toda busca (`p2p.algorithms.search`): `node_id`, `resource_id`,
`ttl` e `algo` (`flooding` ou `random_walk`), mais uma `seed` opcional.

Cada busca devolve: `found`, `location`, `path`, **`messages`** (total de
mensagens), `duplicate_messages`, **`nodes_involved`** /
`nodes_involved_count` e `events` (usados pela animação).

**Uma mensagem = uma transmissão de requisição ou resposta por uma aresta.**
Ela é contada até a localização do recurso chegar à origem ou até a busca
terminar sem encontrá-lo.

### Flooding (`flooding`)

Simulado em rodadas: cada mensagem leva uma rodada para atravessar uma aresta.

1. A origem envia a requisição a todos os vizinhos (o TTL cai 1 por salto).
2. Quem recebe a requisição **pela primeira vez** e não tem o recurso repassa
   a todos os vizinhos, exceto a quem lhe enviou, enquanto houver TTL.
3. Quem recebe a mesma requisição **de novo** a descarta, mas essa mensagem
   foi trocada e **conta** como duplicada. Isso só acontece em redes com ciclos.
4. Quem tem o recurso não repassa: responde pelo caminho por onde a requisição
   chegou (cada salto da resposta é uma mensagem).
5. A busca termina quando a primeira resposta chega à origem. As mensagens que
   já estavam em trânsito nessa rodada também são contadas.

### Random walk com backtracking (`random_walk`)

1. A cada passo, envia a requisição a **um** vizinho aleatório ainda não visitado.
2. Em um beco sem saída, volta (backtrack) ao nó anterior e tenta outro vizinho.
3. Para ao achar o recurso, quando o TTL acaba ou quando não há para onde ir.
   Ao achar, a resposta volta pelo caminho até a origem.
4. Mensagens = passos para frente + backtracks + saltos da resposta.

O TTL limita os saltos **para frente**; o backtrack não consome TTL. Sem seed,
cada execução escolhe um caminho diferente; com seed, o passeio se repete.

## 7. Testes comparativos (Requisito 2)

```bash
python benchmark.py                       # padrão: TTLs 1..12, 10 seeds
python benchmark.py --ttls 1 2 4 8 --seeds 20 --ttl-barras 6
```

Para cada rede válida em `configs/`, cada algoritmo e cada TTL, o script busca
de **todos os nós** para **todos os recursos** que não estão na origem. O
random walk é repetido com várias seeds fixas, então os resultados se repetem.
Também mede a busca por um recurso inexistente, que mostra o custo máximo.

Saídas em `resultados/`:

| Arquivo | Conteúdo |
| --- | --- |
| `resultados.csv` | Tabela completa (topologia × algoritmo × TTL). |
| `resumo.md` | Tabelas prontas para os slides. |
| `mensagens_por_ttl.png` | Mensagens médias × TTL, por topologia. |
| `sucesso_por_ttl.png` | Taxa de sucesso × TTL, por topologia. |
| `comparacao_topologias.png` | Barras por topologia em um TTL fixo. |
| `recurso_inexistente.png` | Custo de uma busca que não encontra nada. |

Topologias incluídas em `configs/`:

| Arquivo | Topologia |
| --- | --- |
| `enunciado_12.txt` | Formato do enunciado, 12 nós, 2–4 vizinhos. |
| `anel_12.json` | Anel (ciclo), todos com 2 vizinhos. |
| `arvore_15.json` | Árvore binária (sem ciclos, folhas com 1 vizinho). |
| `malha_4x4.yaml` | Grade 4×4 (2–4 vizinhos). |
| `aleatoria_30.json` | Aleatória, 30 nós, 2–3 vizinhos. |
| `densa_20.json` | Aleatória densa, 20 nós, 3–6 vizinhos. |
| `replicada_20.json` | 20 nós, cada recurso replicado em 3 nós. |
| `invalida_demo.txt` | Propositalmente inválida (demonstra as validações). |

Principais conclusões, com TTL 4 (ver `resultados/resumo.md`):

- O **flooding** encontra quase sempre (70–100%), mas gasta muito mais
  mensagens. Na rede densa são ~68 por busca, ~48 delas duplicadas.
- O **random walk** gasta poucas mensagens (≈ TTL + volta), mas encontra bem
  menos (14–54%). Precisa de TTL maior para alcançar a mesma taxa.
- **Ciclos e densidade** aumentam o custo do flooding (duplicadas); na árvore
  e no anel não há duplicadas.
- **Replicação** de recursos aumenta a taxa de sucesso do random walk.

## 8. Testes automáticos

```bash
python -m pytest -q
```

Cobrem as validações, a leitura dos três formatos, a contagem de mensagens dos
dois algoritmos, a API web e o terminal.

## 9. API (resumo)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/` | Interface. |
| `GET` | `/api/configs` | Lista as configurações de `configs/`. |
| `GET` | `/api/config/<nome>?strict=1` | Carrega e valida uma configuração. |
| `POST` | `/api/upload` | Valida um arquivo enviado (`filename`, `content`). |
| `POST` | `/api/generate` | Gera uma rede aleatória válida. |
| `POST` | `/api/search` | Executa uma busca. |

```json
{
  "network": { "num_nodes": 4, "min_neighbors": 2, "max_neighbors": 2,
               "nodes": [{"id": "n1", "resources": ["r1"]}],
               "edges": [["n1", "n2"]] },
  "node_id": "n1", "resource_id": "r1", "ttl": 5,
  "algo": "random_walk", "seed": 42
}
```

## 10. Estrutura do projeto

```
├── app.py            # Servidor Flask + API JSON
├── cli.py            # Uso pelo terminal
├── benchmark.py      # Testes comparativos (tabelas e gráficos)
├── requirements.txt
├── p2p/
│   ├── network.py    # Node, Network e validações
│   ├── parser.py     # Leitura de .txt/.json/.yaml
│   ├── algorithms.py # flooding, random_walk, search, SearchResult
│   └── generator.py  # Gerador de redes aleatórias válidas
├── configs/          # Topologias de exemplo
├── resultados/       # Saída do benchmark.py
├── tests/            # Testes automáticos (pytest)
├── templates/index.html
└── static/           # CSS, JS da interface e vis-network (offline)
```
