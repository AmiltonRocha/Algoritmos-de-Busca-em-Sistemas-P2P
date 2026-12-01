/* =====================================================================
   Simulador P2P - logica da interface
   ---------------------------------------------------------------------
   Responsabilidades:
     * carregar configuracoes / gerar redes via API Flask
     * desenhar o grafo com vis-network
     * executar buscas e animar os eventos (mensagens, backtrack, resposta)
     * manter os contadores e o log sincronizados com a animacao
   ===================================================================== */

const $ = (id) => document.getElementById(id);

const NODE_STATE = {
  default: { background: "#1b2540", border: "#33436b" },
  origin: { background: "#16324f", border: "#4da3ff" },
  visited: { background: "#2a2350", border: "#8b7bff" },
  found: { background: "#153a2a", border: "#3ddc84" },
};

const KIND_COLOR = {
  request: "#4da3ff",
  duplicate: "#ff5d6c",
  backtrack: "#ffb020",
  response: "#3ddc84",
};

const KIND_TRAIL = {
  request: "rgba(77,163,255,0.5)",
  duplicate: "rgba(255,93,108,0.45)",
  backtrack: "rgba(255,176,32,0.5)",
  response: "rgba(61,220,132,0.55)",
};

const state = {
  config: null,
  network: null,
  nodes: null,
  edges: null,
  result: null,
  events: [],
  index: 0,
  playing: false,
  busy: false,
  fetching: false,
  token: 0,
  speedMs: 460,
  messages: 0,
  duplicates: 0,
  source: null,
  involved: new Set(),
  foundNode: null,
  origin: null,
  livePath: [],
};

/* ---------------------------------------------------------------------
   Utilidades
   --------------------------------------------------------------------- */
function edgeId(a, b) {
  return [a, b].sort().join("|");
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.errors ? data.errors.join(" ") : data.error;
    throw new Error(detail || `Erro ${response.status}`);
  }
  return data;
}

function toast(message, info = false) {
  const el = $("toast");
  el.textContent = message;
  el.classList.toggle("info", info);
  el.classList.add("show");
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => el.classList.remove("show"), 3600);
}

/* ---------------------------------------------------------------------
   Carregamento de redes
   --------------------------------------------------------------------- */
async function loadConfigList() {
  try {
    const configs = await api("/api/configs");
    const select = $("configSelect");
    select.innerHTML = "";
    for (const cfg of configs) {
      const option = document.createElement("option");
      option.value = cfg.name;
      option.textContent = cfg.label;
      select.appendChild(option);
    }
    if (configs.length) {
      // Abre com a rede do exemplo do enunciado, se existir.
      const preferred = configs.find((cfg) => cfg.name === "enunciado_12.txt") || configs[0];
      select.value = preferred.name;
      await loadConfig(preferred.name);
    }
  } catch (error) {
    toast(error.message);
  }
}

function strictRule() {
  return $("strictRule").checked;
}

function showWarnings(data) {
  if (data.warnings && data.warnings.length) {
    for (const warning of data.warnings) logLine("info", `Aviso: ${warning}`);
  }
}

async function loadConfig(name) {
  try {
    const strict = strictRule() ? "?strict=1" : "";
    const data = await api(`/api/config/${encodeURIComponent(name)}${strict}`);
    state.source = { type: "config", name };
    setNetwork(data.network, data.name);
    showWarnings(data);
  } catch (error) {
    toast(error.message);
  }
}

async function uploadConfig(filename, content) {
  try {
    const data = await api("/api/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, content, strict: strictRule() }),
    });
    state.source = { type: "upload", filename, content };
    setNetwork(data.network, data.name);
    showWarnings(data);
    toast(`Arquivo "${filename}" lido e validado.`, true);
  } catch (error) {
    toast(error.message);
  }
}

function onFileChosen(event) {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => uploadConfig(file.name, String(reader.result));
  reader.readAsText(file);
  event.target.value = "";
}

function reloadSource() {
  if (!state.source) return;
  if (state.source.type === "config") loadConfig(state.source.name);
  else if (state.source.type === "upload") uploadConfig(state.source.filename, state.source.content);
}

async function generateNetwork() {
  const body = {
    num_nodes: Number($("genNodes").value) || 12,
    num_resources: Number($("genResources").value) || undefined,
    min_neighbors: Number($("genMin").value) || 2,
    max_neighbors: Number($("genMax").value) || 3,
    seed: $("genSeed").value === "" ? null : Number($("genSeed").value),
    strict: strictRule(),
  };
  try {
    const data = await api("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    state.source = { type: "generated" };
    setNetwork(data.network, "rede gerada");
    toast("Rede aleatoria gerada e validada.", true);
  } catch (error) {
    toast(error.message);
  }
}

function randomizeResources() {
  if (!state.config) {
    toast("Carregue uma rede primeiro.");
    return;
  }

  const previousOrigin = $("originSelect").value;

  // Junta todos os recursos e embaralha (Fisher-Yates).
  const all = [];
  for (const node of state.config.nodes) all.push(...node.resources);
  for (let i = all.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [all[i], all[j]] = [all[j], all[i]];
  }

  // Redistribui mantendo a mesma quantidade de recursos por no.
  let cursor = 0;
  for (const node of state.config.nodes) {
    const count = node.resources.length;
    node.resources = all.slice(cursor, cursor + count);
    cursor += count;
    state.nodes.update({
      id: node.id,
      title: `Recursos: ${node.resources.join(", ")}`,
    });
  }

  cancelPlayback();
  resetResults();
  populateSelectors(state.config, previousOrigin);
  $("statTtl").textContent = $("ttlInput").value;
  toast("Recursos randomizados.", true);
}

/* ---------------------------------------------------------------------
   Construcao do grafo (vis-network)
   --------------------------------------------------------------------- */
function setNetwork(config, name) {
  state.config = config;
  cancelPlayback();
  resetResults();

  populateSelectors(config);
  updateNetworkInfo(config);
  drawGraph(config);

  $("emptyState").classList.add("hidden");
  $("statTtl").textContent = $("ttlInput").value;
  logLine("info", `Rede "${name || "atual"}" carregada: ${config.nodes.length} nos.`);
}

function populateSelectors(config, preferredOrigin) {
  const originSelect = $("originSelect");
  const resourceSelect = $("resourceSelect");

  originSelect.innerHTML = "";
  for (const node of config.nodes) {
    const option = document.createElement("option");
    option.value = node.id;
    option.textContent = node.id;
    originSelect.appendChild(option);
  }
  if (preferredOrigin && config.nodes.some((node) => node.id === preferredOrigin)) {
    originSelect.value = preferredOrigin;
  }

  const resources = [];
  for (const node of config.nodes) {
    for (const resource of node.resources) resources.push(resource);
  }
  resources.sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));

  resourceSelect.innerHTML = "";
  for (const resource of resources) {
    const option = document.createElement("option");
    option.value = resource;
    option.textContent = resource;
    resourceSelect.appendChild(option);
  }

  // Por padrao, escolhe um recurso que NAO esteja na origem, para que a
  // busca realmente percorra a rede.
  const originNode = config.nodes.find((node) => node.id === originSelect.value);
  if (originNode) {
    const away = resources.find((resource) => !originNode.resources.includes(resource));
    if (away) resourceSelect.value = away;
  }
}

function updateNetworkInfo(config) {
  const resources = config.nodes.reduce((acc, n) => acc + n.resources.length, 0);
  $("infoNodes").textContent = config.nodes.length;
  $("infoEdges").textContent = config.edges.length;
  $("infoResources").textContent = resources;
  $("infoDegree").textContent = `${config.min_neighbors} / ${config.max_neighbors}`;
}

function drawGraph(config) {
  if (state.network) {
    state.network.destroy();
    state.network = null;
  }

  const nodes = config.nodes.map((node) => ({
    id: node.id,
    label: node.id,
    title: `Recursos: ${node.resources.join(", ")}`,
    shape: "dot",
    size: 22,
    borderWidth: 2,
    color: {
      background: NODE_STATE.default.background,
      border: NODE_STATE.default.border,
      highlight: { background: "#243354", border: "#5a7ab0" },
    },
    font: { color: "#e6edf7", size: 14, face: "Segoe UI, sans-serif" },
  }));

  const edges = config.edges.map(([a, b]) => ({
    id: edgeId(a, b),
    from: a,
    to: b,
    color: { color: "#2a3654", highlight: "#3f5480", hover: "#3f5480" },
    width: 2,
    smooth: false,
  }));

  state.nodes = new vis.DataSet(nodes);
  state.edges = new vis.DataSet(edges);

  const options = {
    autoResize: true,
    interaction: { hover: true, tooltipDelay: 150 },
    physics: {
      barnesHut: {
        gravitationalConstant: -9000,
        springLength: 130,
        springConstant: 0.05,
        damping: 0.4,
      },
      stabilization: { iterations: 300, fit: true },
    },
    edges: { selectionWidth: 1.5 },
    nodes: { shadow: { enabled: true, color: "rgba(0,0,0,0.35)", size: 8 } },
  };

  state.network = new vis.Network($("network"), { nodes: state.nodes, edges: state.edges }, options);

  // Congela o layout apos estabilizar para que a animacao use posicoes fixas.
  state.network.once("stabilizationIterationsDone", () => {
    if (state.network) state.network.setOptions({ physics: false });
  });
}

/* ---------------------------------------------------------------------
   Estados visuais
   --------------------------------------------------------------------- */
function setNodeState(id, name) {
  const color = NODE_STATE[name] || NODE_STATE.default;
  state.nodes.update({
    id,
    color: {
      background: color.background,
      border: color.border,
      highlight: { background: color.background, border: color.border },
    },
    borderWidth: name === "default" ? 2 : 4,
  });
}

function markVisited(id) {
  if (id === state.foundNode || id === state.origin) return;
  setNodeState(id, "visited");
}

function resetVisuals() {
  if (!state.nodes) return;
  for (const node of state.nodes.get()) setNodeState(node.id, "default");
  for (const edge of state.edges.get()) {
    state.edges.update({
      id: edge.id,
      color: { color: "#2a3654", highlight: "#3f5480", hover: "#3f5480" },
      width: 2,
    });
  }
  document.querySelectorAll(".packet").forEach((el) => el.remove());
}

function trailEdge(a, b, kind) {
  state.edges.update({
    id: edgeId(a, b),
    color: { color: KIND_TRAIL[kind], highlight: KIND_TRAIL[kind], hover: KIND_TRAIL[kind] },
    width: 3,
  });
}

/* ---------------------------------------------------------------------
   Animacao de um pacote viajando por uma aresta
   --------------------------------------------------------------------- */
function animatePacket(from, to, kind) {
  return new Promise((resolve) => {
    if (!state.network || from === to) {
      resolve();
      return;
    }

    const token = state.token;
    const positions = state.network.getPositions([from, to]);
    if (!positions[from] || !positions[to]) {
      resolve();
      return;
    }

    const p1 = state.network.canvasToDOM(positions[from]);
    const p2 = state.network.canvasToDOM(positions[to]);
    const color = KIND_COLOR[kind];

    const dot = document.createElement("div");
    dot.className = "packet";
    dot.style.background = color;
    dot.style.boxShadow = `0 0 14px ${color}, 0 0 4px #fff`;
    dot.style.left = `${p1.x}px`;
    dot.style.top = `${p1.y}px`;
    $("network").appendChild(dot);

    // Destaca a aresta enquanto a mensagem viaja.
    state.edges.update({
      id: edgeId(from, to),
      color: { color, highlight: color, hover: color },
      width: 6,
    });

    const duration = Math.max(80, state.speedMs);
    const start = performance.now();

    function frame(now) {
      if (token !== state.token) {
        dot.remove();
        resolve();
        return;
      }
      const t = Math.min(1, (now - start) / duration);
      const x = p1.x + (p2.x - p1.x) * t;
      const y = p1.y + (p2.y - p1.y) * t;
      dot.style.left = `${x}px`;
      dot.style.top = `${y}px`;
      if (t < 1) {
        requestAnimationFrame(frame);
      } else {
        dot.remove();
        if (token === state.token) trailEdge(from, to, kind);
        resolve();
      }
    }
    requestAnimationFrame(frame);
  });
}

/* ---------------------------------------------------------------------
   Execucao / animacao de uma busca
   --------------------------------------------------------------------- */
async function runSearch() {
  if (!state.config) {
    toast("Carregue uma rede primeiro.");
    return;
  }
  if (state.fetching) return;

  cancelPlayback();
  resetVisuals();
  resetCounters();

  const body = {
    network: state.config,
    node_id: $("originSelect").value,
    resource_id: $("resourceSelect").value,
    ttl: Number($("ttlInput").value) || 0,
    algo: $("algoSelect").value,
    seed: $("seedInput").value === "" ? null : Number($("seedInput").value),
    strict: strictRule(),
  };

  setStatus("searching", "Executando busca…");

  let result;
  state.fetching = true;
  try {
    result = await api("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    setStatus("idle", "Aguardando busca");
    toast(error.message);
    return;
  } finally {
    state.fetching = false;
  }

  state.result = result;
  state.events = result.events;
  state.index = 0;
  state.origin = result.origin;
  state.foundNode = result.location;
  state.livePath = [result.origin];

  // Destaca origem.
  setNodeState(result.origin, "origin");
  state.involved.add(result.origin);
  updateCounterDisplay();
  renderPath(state.livePath, false);

  $("statTtl").textContent = result.ttl;
  $("eventLog").innerHTML = "";
  logLine(
    "info",
    `Busca por "${result.resource}" a partir de ${result.origin} ` +
      `(${algoLabel(result.algorithm)}, TTL ${result.ttl}).`
  );

  updateProgress();
  state.playing = true;
  updatePlayButton();
  playLoop(state.token);
}

async function playLoop(token) {
  while (state.playing && token === state.token && state.index < state.events.length) {
    await animateEvent(state.events[state.index]);
    if (token !== state.token) return;
    state.index += 1;
    updateProgress();
  }
  if (token !== state.token) return;
  if (state.index >= state.events.length) {
    state.playing = false;
    updatePlayButton();
    finalize();
  }
}

async function animateEvent(event) {
  const isWalk = state.result && state.result.algorithm === "random_walk";
  switch (event.type) {
    case "request":
      if (event.duplicate) {
        await animatePacket(event.from, event.to, "duplicate");
        state.messages += 1;
        state.duplicates += 1;
        state.involved.add(event.to);
        updateCounterDisplay();
        logLine("dup", `${event.from} → ${event.to} · duplicada (já recebida, descartada)`);
        break;
      }
      await animatePacket(event.from, event.to, "request");
      state.messages += 1;
      state.involved.add(event.to);
      markVisited(event.to);
      updateCounterDisplay();
      if (isWalk) {
        state.livePath.push(event.to);
        renderPath(state.livePath, false);
      }
      logLine("req", `${event.from} → ${event.to} · requisição (TTL ${event.ttl})`);
      break;

    case "backtrack":
      await animatePacket(event.from, event.to, "backtrack");
      state.messages += 1;
      state.involved.add(event.to);
      markVisited(event.to);
      updateCounterDisplay();
      if (isWalk && state.livePath.length > 1) {
        state.livePath.pop();
        renderPath(state.livePath, false);
      }
      logLine("back", `${event.from} ↺ ${event.to} · backtrack`);
      break;

    case "response":
      await animatePacket(event.from, event.to, "response");
      state.messages += 1;
      markVisited(event.from);
      updateCounterDisplay();
      logLine("resp", `${event.from} → ${event.to} · resposta ao pedido`);
      break;

    case "found":
      state.foundNode = event.node;
      state.involved.add(event.node);
      setNodeState(event.node, "found");
      updateCounterDisplay();
      if (isWalk) renderPath(state.livePath, true);
      logLine("found", `Recurso "${event.resource}" encontrado em ${event.node}.`);
      break;

    default:
      break;
  }
}

function finalize() {
  if (!state.result) return;
  const result = state.result;

  state.messages = result.messages;
  state.duplicates = result.duplicate_messages || 0;
  state.involved = new Set(result.nodes_involved);
  updateCounterDisplay();
  $("statLocation").textContent = result.location || "—";

  if (result.found) {
    setStatus("found", `Encontrado em ${result.location}`);
  } else {
    setStatus("notfound", "Não encontrado");
  }

  renderPath(result.path, result.found);
  logLine(
    "info",
    `Fim: ${result.messages} mensagens (${state.duplicates} duplicadas), ` +
      `${result.nodes_involved_count} nós envolvidos.`
  );
  updatePlayButton();
}

function cancelPlayback() {
  state.token += 1;
  state.playing = false;
  state.busy = false;
  updatePlayButton();
}

function resetResults() {
  state.result = null;
  state.events = [];
  state.index = 0;
  state.foundNode = null;
  state.origin = null;
  state.livePath = [];
  resetVisuals();
  resetCounters();
  setStatus("idle", "Aguardando busca");
  $("statLocation").textContent = "—";
  $("statTtl").textContent = "—";
  $("pathChips").innerHTML = '<span class="muted">—</span>';
  $("eventLog").innerHTML = '<div class="muted">Nenhuma busca executada.</div>';
  updateProgress();
}

function resetCounters() {
  state.messages = 0;
  state.duplicates = 0;
  state.involved = new Set();
  updateCounterDisplay();
}

function updateCounterDisplay() {
  $("statMessages").textContent = state.messages;
  $("statNodes").textContent = state.involved.size;
  $("statDup").textContent = state.duplicates;
}

/* ---------------------------------------------------------------------
   Controles de reproducao
   --------------------------------------------------------------------- */
function togglePlay() {
  if (state.busy || !state.events.length) return;

  if (state.index >= state.events.length) {
    runSearch();
    return;
  }

  if (state.playing) {
    state.playing = false;
    updatePlayButton();
    return;
  }

  state.playing = true;
  updatePlayButton();
  playLoop(state.token);
}

async function stepOnce() {
  if (state.playing || state.busy || !state.events.length) return;
  if (state.index >= state.events.length) return;
  state.busy = true;
  state.playing = false;
  const token = state.token;
  try {
    await animateEvent(state.events[state.index]);
    if (token !== state.token) return;
    state.index += 1;
    updateProgress();
    if (state.index >= state.events.length) finalize();
  } finally {
    state.busy = false;
  }
}

function restartAnimation() {
  if (!state.events.length) return;
  cancelPlayback();
  resetVisuals();
  resetCounters();
  state.index = 0;
  state.foundNode = state.result ? state.result.location : null;
  state.livePath = state.origin ? [state.origin] : [];
  if (state.origin) {
    setNodeState(state.origin, "origin");
    state.involved.add(state.origin);
  }
  updateCounterDisplay();
  renderPath(state.livePath, false);
  $("eventLog").innerHTML = "";
  setStatus("searching", "Executando busca…");
  updateProgress();
  updatePlayButton();
}

function updatePlayButton() {
  const btn = $("playPauseBtn");
  btn.textContent = state.playing ? "⏸" : "▶";
  if (state.playing) {
    btn.title = "Pausar";
  } else if (state.events.length && state.index >= state.events.length) {
    btn.title = "Nova busca";
  } else {
    btn.title = "Continuar";
  }
}

function updateProgress() {
  $("progressText").textContent = `${state.index} / ${state.events.length}`;
}

/* ---------------------------------------------------------------------
   Resultado / log
   --------------------------------------------------------------------- */
function setStatus(kind, text) {
  const badge = $("statusBadge");
  badge.className = `status-badge ${kind}`;
  badge.textContent = text;
}

function renderPath(path, found) {
  const container = $("pathChips");
  container.innerHTML = "";
  if (!path || !path.length) {
    container.innerHTML = '<span class="muted">—</span>';
    return;
  }
  path.forEach((node, i) => {
    if (i > 0) {
      const arrow = document.createElement("span");
      arrow.className = "chip arrow";
      arrow.textContent = "→";
      container.appendChild(arrow);
    }
    const chip = document.createElement("span");
    chip.className = "chip";
    if (found && i === path.length - 1) chip.classList.add("found-chip");
    chip.textContent = node;
    container.appendChild(chip);
  });
}

function logLine(kind, text) {
  const log = $("eventLog");
  const placeholder = log.querySelector(".muted");
  if (placeholder) log.innerHTML = "";

  const line = document.createElement("div");
  line.className = "log-line";

  const tag = document.createElement("span");
  tag.className = `tag ${kind}`;
  const tags = { req: "REQ", dup: "DUP", back: "BACK", resp: "RESP", found: "OK", info: "··" };
  tag.textContent = tags[kind] || "··";

  const message = document.createElement("span");
  message.textContent = text;

  line.appendChild(tag);
  line.appendChild(message);
  log.appendChild(line);
  log.scrollTop = log.scrollHeight;
}

function algoLabel(algo) {
  return algo === "random_walk" ? "random walk" : "flooding";
}

/* ---------------------------------------------------------------------
   Inicializacao
   --------------------------------------------------------------------- */
function bindEvents() {
  $("loadConfigBtn").addEventListener("click", () => loadConfig($("configSelect").value));
  $("randomizeBtn").addEventListener("click", randomizeResources);
  $("fileInput").addEventListener("change", onFileChosen);
  $("strictRule").addEventListener("change", () => {
    if (state.source && state.source.type === "generated") {
      toast("A regra será aplicada na próxima busca ou rede gerada.", true);
    } else {
      reloadSource();
    }
  });
  $("generateBtn").addEventListener("click", generateNetwork);
  $("searchBtn").addEventListener("click", runSearch);
  $("resetBtn").addEventListener("click", () => {
    cancelPlayback();
    resetResults();
  });

  $("playPauseBtn").addEventListener("click", togglePlay);
  $("stepBtn").addEventListener("click", stepOnce);
  $("restartBtn").addEventListener("click", restartAnimation);

  $("speedRange").addEventListener("input", (event) => {
    const value = Number(event.target.value);
    state.speedMs = 1000 - value * 90;
  });

  window.addEventListener("resize", () => {
    if (state.network) state.network.redraw();
  });
}

document.addEventListener("DOMContentLoaded", () => {
  state.speedMs = 1000 - Number($("speedRange").value) * 90;
  bindEvents();
  loadConfigList();
});
