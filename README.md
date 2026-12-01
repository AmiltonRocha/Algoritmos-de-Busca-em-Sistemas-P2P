# Simulador de Busca em Redes P2P

Implementação do **Trabalho 7 — Algoritmos de Busca em Sistemas P2P**
(Computação Distribuída — Prof. Nabor C. Mendonça).

O programa lê um arquivo de configuração, monta uma rede P2P não estruturada,
valida a rede e permite executar buscas por recursos com **dois algoritmos**:

- **Flooding** (inundação)
- **Random Walk com backtracking** (passeio aleatório não determinístico)

Tudo é apresentado em uma interface web com **grafo animado**, onde é possível
ver o caminho da busca, as mensagens viajando pelas arestas, o TTL e os
contadores de **mensagens trocadas** e **nós envolvidos** em tempo real.

> Observação: o enunciado cita variantes "informadas", mas conforme orientação
> do professor o escopo implementado é apenas **flooding** e **random walk com
> backtracking**.

---

## 1. Como executar

Pré-requisitos: Python 3.10+ e as dependências abaixo.

```bash
pip install -r requirements.txt
```

Inicie o servidor:

```bash
python3 app.py
```

Abra no navegador:

```
http://127.0.0.1:5000
```

A interface já carrega uma configuração de exemplo automaticamente. Para
apresentar, use os controles do painel esquerdo.

---

## 2. Estrutura do projeto

```
AV3 Nabot Trabalho 7/
├── app.py                     # Servidor Flask + API JSON (interface <-> lógica)
├── requirements.txt           # Dependências (Flask, PyYAML)
├── README.md                  # Este arquivo
│
├── p2p/                       # Núcleo da simulação (sem dependência da interface)
│   ├── __init__.py            # Exporta as funções principais do pacote
│   ├── network.py             # Modelo da rede (Node, Network) + validações
│   ├── parser.py              # Leitura de configs (.json/.yaml/.txt)
│   ├── algorithms.py          # Flooding e Random Walk + SearchResult
│   └── generator.py           # Gerador de redes aleatórias válidas
│
├── configs/                   # Redes de exemplo prontas para apresentar
│   └── anel_12.json           # Anel/ciclo de 12 nós (cada nó com grau 2)
│
├── templates/
│   └── index.html             # Página única da interface
│
└── static/
    ├── css/style.css          # Estilo (tema escuro da apresentação)
    ├── js/app.js              # Toda a lógica da interface e da animação
    └── vendor/vis-network.min.js  # Biblioteca de grafos (local, funciona offline)
```

---

## 3. Formato do arquivo de configuração

A rede pode ser descrita em **JSON**, **YAML** ou no **texto simples** do
enunciado. O programa normaliza tudo para o mesmo formato interno.

### JSON (recomendado)

```json
{
  "num_nodes": 6,
  "min_neighbors": 2,
  "max_neighbors": 3,
  "nodes": [
    { "id": "n1", "resources": ["r1", "r2"] },
    { "id": "n2", "resources": ["r3"] }
  ],
  "edges": [["n1", "n2"], ["n2", "n3"]]
}
```

### YAML

```yaml
num_nodes: 6
min_neighbors: 2
max_neighbors: 3
resources:
  n1: [r1, r2]
  n2: [r3]
edges:
  - [n1, n2]
  - [n2, n3]
```

### Texto simples (formato do enunciado)

```text
num_nodes: 12
min_neighbors: 2
max_neighbors: 3
resources:
    n1: r1, r2, r3
    n2: r4, r5
edges:
    n1, n2
    n1, n3
    n2, n4
```

> No texto simples, a indentação das seções `resources:` e `edges:` é o que
> indica que as linhas pertencem àquela seção.

---

## 4. Validações obrigatórias (Requisito II)

Toda rede carregada (de arquivo ou gerada) passa por `Network.validate()`.
Se qualquer regra falhar, a interface exibe o erro e não permite buscar:

1. **Rede conexa** — existe caminho entre qualquer par de nós (BFS).
2. **Grau dos nós** — cada nó tem entre `min_neighbors` e `max_neighbors`
   vizinhos, e esses parâmetros devem respeitar a **regra do trabalho:
   mínimo 2 e máximo 3 vizinhos por nó** (`min_neighbors >= 2` e
   `max_neighbors <= 3`). Ou seja, é rejeitada qualquer rede com nó de grau 1
   ou de grau 4+.
3. **Nenhum nó sem recursos**.
4. **Sem auto-arestas** (nó ligado a ele mesmo).
5. Extras: `num_nodes` coerente com os nós encontrados, `min <= max`,
   `max <= num_nodes - 1` e **IDs de recursos únicos**.

> As configurações de exemplo em `configs/` e o gerador de redes aleatórias já
> produzem apenas redes com grau entre 2 e 3.

---

## 5. Algoritmos e como as mensagens são contadas

Os dois algoritmos recebem: `node_id` (origem), `resource_id`, `ttl` e,
opcionalmente, uma `seed` (para reproduzir um passeio aleatório).

Cada busca retorna:

- `found` / `location`: se achou e em qual nó;
- `messages`: total de mensagens trocadas;
- `nodes_involved` / `nodes_involved_count`: nós que participaram;
- `path`: caminho da busca (origem → localização);
- `events`: lista de eventos usada pela animação.

**Uma mensagem = uma transmissão de requisição/resposta por uma aresta.**

### Flooding — `p2p/algorithms.py::flooding`

1. A origem envia a requisição para **todos** os vizinhos (decrementando o TTL).
2. Cada nó que recebe repassa para todos os vizinhos ainda não visitados.
3. No instante em que a requisição alcança um nó que possui o recurso, a
   inundação **para imediatamente** (não envia mais requisições); a resposta
   volta pela árvore de busca até a origem.
4. A resposta volta pela árvore de busca até a origem (cada salto de volta
   também conta como mensagem).

Custo alto de mensagens, mas grande alcance.

### Random Walk com backtracking — `p2p/algorithms.py::random_walk`

1. A origem escolhe **um** vizinho aleatório e envia a requisição só para ele.
2. O nó escolhido repete o processo escolhendo outro vizinho não visitado.
3. Se chegar a um beco sem saída (ou o TTL acabar), o passeio **volta**
   (*backtrack*) ao nó anterior e tenta outro vizinho.
4. Ao encontrar o recurso, a resposta volta pelo caminho percorrido até a origem.

É **não determinístico**: cada execução pode escolher um caminho diferente
(use o campo *Seed* para repetir uma execução específica).

### TTL

O TTL limita quantos saltos **para frente** a requisição pode dar a partir da
origem. Cada salto para frente decrementa o TTL; ao chegar a zero a busca para.
No random walk, o **backtrack não consome TTL** (é um retorno, não avanço).

---

## 6. Mapa das funções (onde está cada coisa)

### `app.py` — servidor e API

| Função | Para que serve |
| --- | --- |
| `_config_paths()` | Lista os arquivos de configuração disponíveis em `configs/`. |
| `index()` | Entrega a página `templates/index.html`. |
| `api_configs()` | `GET /api/configs` — lista as configurações para o seletor. |
| `api_config(name)` | `GET /api/config/<nome>` — lê, normaliza e valida uma config; devolve a rede em JSON. |
| `api_generate()` | `POST /api/generate` — gera uma rede aleatória válida. |
| `api_search()` | `POST /api/search` — valida a rede, executa flooding/random walk e devolve o resultado com os eventos. |

### `p2p/network.py` — modelo e validação

| Item | Para que serve |
| --- | --- |
| `Node` | Representa um nó: `id`, `resources` (recursos) e `neighbors` (vizinhos imediatos). |
| `Network.__init__` | Monta a rede, normaliza arestas (sem duplicatas/auto-laço) e reconstrói a adjacência. |
| `Network.from_config(config)` | Cria a rede a partir do dicionário canônico. |
| `Network._rebuild_adjacency()` | Preenche a lista de vizinhos de cada nó (relação bidirecional). |
| `Network.validate()` | Executa **todas** as validações do Requisito II e devolve a lista de erros. |
| `Network.is_connected()` | Verifica se a rede é conexa (BFS). |
| `Network.find_resource(id)` | Diz quais nós possuem um recurso. |
| `Network.all_resources()` | Lista todos os recursos da rede. |
| `Network.shortest_path(a, b)` | Caminho mais curto por BFS (apoio). |
| `Network.to_dict()` | Serializa a rede para JSON (usado pela API). |

### `p2p/parser.py` — leitura de arquivos

| Função | Para que serve |
| --- | --- |
| `_as_list(value)` | Converte `"r1, r2"` ou `["r1","r2"]` em lista de recursos. |
| `normalize_config(raw)` | Converte qualquer formato cru (resources/nodes/edges) para o formato canônico. |
| `parse_txt(text)` | Interpreta o formato de texto simples do enunciado. |
| `load_config_file(path)` | Detecta a extensão (`.json`, `.yaml`, `.yml`, `.txt`) e devolve a config normalizada. |

### `p2p/algorithms.py` — algoritmos de busca

| Item | Para que serve |
| --- | --- |
| `SearchResult` | Estrutura do resultado: `found`, `location`, `path`, `messages`, `nodes_involved`, `events`. |
| `SearchResult.messages` | Conta as mensagens a partir dos eventos (`request`/`backtrack`/`response`). |
| `SearchResult.to_dict()` | Serializa o resultado para a API/interface. |
| `_rng(seed)` | Cria o gerador aleatório (com seed = reproduzível; sem seed = aleatório). |
| `flooding(...)` | Implementa a busca por inundação limitada por TTL. |
| `random_walk(...)` | Implementa o passeio aleatório com backtracking limitado por TTL. |

### `p2p/generator.py` — geração de redes

| Função | Para que serve |
| --- | --- |
| `generate_network(...)` | Gera uma rede aleatória válida (árvore geradora + arestas extras + ajuste de grau) e distribui recursos únicos. |
| `_try_generate(...)` | Uma tentativa de montar o grafo respeitando os graus mínimo/máximo. |

### `static/js/app.js` — interface e animação

| Função | Para que serve |
| --- | --- |
| `api(url, options)` | Chamadas HTTP com tratamento de erro. |
| `loadConfigList()` / `loadConfig(name)` | Preenche o seletor e carrega a rede escolhida. |
| `generateNetwork()` | Chama `/api/generate` com os parâmetros do formulário. |
| `setNetwork(config, name)` | Aplica a rede na interface (seletores, informações, grafo). |
| `populateSelectors(config)` | Preenche os seletores de nó de origem e de recurso. |
| `updateNetworkInfo(config)` | Atualiza o resumo (nós, arestas, recursos, graus). |
| `drawGraph(config)` | Desenha o grafo com vis-network e congela o layout após estabilizar. |
| `setNodeState(id, name)` | Pinta um nó como padrão/origem/visitado/encontrado. |
| `markVisited(id)` | Marca um nó como visitado (sem sobrescrever origem/encontrado). |
| `resetVisuals()` | Limpa cores, trilhas e pacotes da animação. |
| `trailEdge(a, b, kind)` | Deixa a aresta com a cor da trilha (requisição/backtrack/resposta). |
| `animatePacket(from, to, kind)` | Anima o pacote de mensagem viajando pela aresta. |
| `runSearch()` | Coleta parâmetros, chama `/api/search` e inicia a animação. |
| `playLoop(token)` | Laço que reproduz os eventos em sequência. |
| `animateEvent(event)` | Executa/anima um evento (requisição, backtrack, resposta, encontrado). |
| `finalize()` | Mostra o resultado final (encontrado/não encontrado, caminho, totais). |
| `togglePlay()` / `stepOnce()` / `restartAnimation()` | Controles de reprodução (play/pause, passo, reiniciar). |
| `updateCounterDisplay()` / `updateProgress()` | Atualizam contadores e a barra de progresso. |
| `renderPath(path, found)` | Desenha o caminho da busca como "chips". |
| `logLine(kind, text)` | Escreve uma linha no log de eventos. |
| `bindEvents()` | Liga os botões/inputs às funções. |

---

## 7. Como usar a interface (roteiro de apresentação)

1. **Carregar a rede** — a configuração **Anel 12** já vem selecionada; clique
   em **Carregar configuração**. O grafo aparece e o painel mostra nós,
   arestas, recursos e limites de vizinhança (2 a 3 por nó).
2. **Randomizar recursos** (opcional) — clique em **Randomizar recursos** para
   sortear de novo qual nó possui cada recurso (passe o mouse num nó para ver
   os recursos dele).
3. **Gerar topologia nova** (opcional) — abra **Gerar rede aleatória**, ajuste
   número de nós e graus e clique em **Gerar rede**.
4. **Escolher a busca** — selecione o nó de origem, o recurso, o algoritmo
   (**Flooding** ou **Random Walk**), o **TTL** e, se quiser, uma **Seed**.
5. **Iniciar busca** — clique em **Iniciar busca**. A animação mostra:
   - o **nó de origem** em azul;
   - os nós **visitados** em roxo;
   - o **pacote azul** = requisição, **âmbar** = backtrack, **verde** = resposta;
   - o nó **encontrado** em verde.
6. **Controles** — ⏸/▶ pausa/continua; **ao terminar, ▶ dispara uma nova busca**
   (aleatória se a *seed* estiver vazia); ⟲ reinicia a animação da última busca;
   **Passo a passo** avança uma mensagem por clique, ao lado da velocidade. No
   random walk o **caminho vai aparecendo aos poucos** a cada passo (e diminui
   quando há backtrack).
7. **Resultado** — o painel direito mostra **mensagens trocadas**, **nós
   envolvidos**, **localização** e o **caminho da busca**, além do log detalhado.

Sugestão de comparação para os slides/demonstração:

- mesma rede e mesmo recurso, variando **flooding × random walk**;
- variando o **TTL** (mostra quando a busca deixa de encontrar);
- usando **Gerar rede aleatória** para criar outras topologias (sempre com 2 a 3
  vizinhos por nó) e comparar com o anel.

---

## 8. API (resumo)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/` | Interface. |
| `GET` | `/api/configs` | Lista configurações. |
| `GET` | `/api/config/<nome>` | Carrega/valida uma configuração. |
| `POST` | `/api/generate` | Gera rede aleatória válida. |
| `POST` | `/api/search` | Executa uma busca. |

Exemplo de corpo do `POST /api/search`:

```json
{
  "network": { "num_nodes": 6, "min_neighbors": 2, "max_neighbors": 3,
               "nodes": [{"id": "n1", "resources": ["r1"]}],
               "edges": [["n1", "n2"]] },
  "node_id": "n1",
  "resource_id": "r1",
  "ttl": 5,
  "algorithm": "random_walk",
  "seed": 42
}
```

---

## 9. Uso pelo terminal (sem interface)

A lógica também pode ser usada diretamente em Python:

```python
from p2p.parser import load_config_file
from p2p.network import Network
from p2p.algorithms import flooding, random_walk

config = load_config_file("configs/anel_12.json")
network = Network.from_config(config)

print(network.validate())            # [] significa rede válida

resultado = random_walk(network, "n1", "r9", ttl=8, seed=1)
print(resultado.found, resultado.location)
print(resultado.messages, len(resultado.nodes_involved))
print(resultado.path)
```
# Algoritmos-de-Busca-em-Sistemas-P2P
