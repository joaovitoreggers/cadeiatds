// Painel da Cadeia da Festa Junina — 3º TDS
//
// Cronômetros rodam no navegador, calculados a partir de "solta_prevista"
// (instante absoluto vindo do servidor). Assim não dependemos do relógio
// do cliente para durações, e múltiplos cartões contam independentemente.
//
// PODERIA EVOLUIR: trocar este polling (setInterval -> painel.json) por
// WebSockets (Django Channels) para atualização instantânea do telão.

(function () {
  "use strict";

  const bootstrapEl = document.getElementById("bootstrap");
  const cfg = JSON.parse(bootstrapEl.textContent.trim());

  const presosIniciais = cfg.presosIniciais;
  const urlPainelJson = cfg.urls.painelJson;
  const urlSoltarTpl = cfg.urls.soltar;      // ".../preso/0/soltar/"
  const urlAjustarTpl = cfg.urls.ajustar;    // ".../preso/0/ajustar/"
  const urlLogin = cfg.urls.login;           // "/login/" — usado ao detectar sessão expirada.
  const csrfToken = cfg.csrfToken;
  const urlAlarme = cfg.alarme;
  // Passo dos botões de ajuste, vindo do backend (cadeia/constants.py) —
  // assimétrico de propósito: diminuir é mais granular que aumentar.
  const ajusteMenosMinutos = cfg.ajusteMenosMinutos;
  const ajusteMaisMinutos = cfg.ajusteMaisMinutos;
  // Define se os botões de ação (ajuste de tempo / Soltar) aparecem e funcionam.
  // Animadores logados received podeEditar=true no boot e no polling.
  let podeEditar = !!cfg.podeEditar;

  const grade = document.getElementById("grade");
  const vazio = document.getElementById("vazio");
  const statPresos = document.getElementById("stat-presos");
  const rankingLista = document.getElementById("ranking-lista");

  const tplCartao = document.getElementById("tpl-cartao");

  // Estado do cliente: id -> { preso, cartaoRefs, alarmado }
  const estado = new Map();

  // Janela de carência após (re)carregamento: o alarme só dispara quando um
  // cartão transita para zero AO VIVO durante a sessão, nunca na recarga.
  // 2s bastam para cobrir o primeiro tick (250ms) e clocks desalinhados.
  const CARREGADO_EM = Date.now();
  const GRACA_MS = 2000;
  function recemCarregado() {
    return Date.now() - CARREGADO_EM < GRACA_MS;
  }

  // ----- Áudio/alarme -----
  // Dispensa clique/aviso: o navegador bloqueia autoplay, mas botões do
  // painel (±5 min / Soltar) marcam a interação que libera o áudio; o alarme
  // em si só dispara quando um cartão zera ao vivo.
  let audio;

  function criarAudio() {
    audio = new Audio(urlAlarme);
    audio.preload = "auto";
    audio.load();
  }

  function tocarAlarme() {
    if (!audio) criarAudio();
    audio.currentTime = 0;
    audio.play().catch(() => {});
    // Toca só os primeiros 4 segundos da sirene, depois silencia.
    clearTimeout(audio._timer);
    audio._timer = setTimeout(() => {
      if (audio) { audio.pause(); audio.currentTime = 0; }
    }, 4000);
  }

  // ----- Utilidades de URL com placeholder -----
  function urlPorId(tpl, id) {
    // tpl contém "/0/" como placeholder do <int:preso_id>.
    return tpl.replace("/0/", "/" + id + "/");
  }

  // ----- Formatação de tempo -----
  // Constantes de preço — espelham cadeia/constants.py (INCREMENTO_MINUTOS=5,
  // PRECO_POR_INCREMENTO_MINUTOS=5). Mantidas aqui para atualização otimista
  // do valor/total sem esperar o servidor responder.
  const PRECO_INCREMENTO_MINUTOS = 5;
  const PRECO_POR_INCREMENTO = 5;

  function fmtValor(v) {
    return "Valor: R$ " + Number(v).toFixed(2).replace(".", ",");
  }

  function fmtMmSs(seg) {
    // Math.floor (e não round) para cronômetro regressivo: todos os cartões
    // decrementam juntos, exatamente na fronteira de cada segundo real.
    seg = Math.max(0, Math.floor(seg));
    const m = Math.floor(seg / 60);
    const s = seg % 60;
    return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
  }

  function parseIso(iso) {
    if (!iso) return null;
    return new Date(iso);
  }

  // ----- Renderização de cartões -----
  function aplicarPermissoesCartao(no) {
    // Mostra/oculta o bloco de botões conforme o usuário está logado.
    no.querySelector(".cartao-acoes").style.display = podeEditar ? "" : "none";
  }

  function criarCartao(preso) {
    const no = tplCartao.content.firstElementChild.cloneNode(true);
    no.dataset.id = preso.id;

    no.querySelector(".cartao-nome").textContent = preso.nome;
    no.querySelector(".cartao-serie").textContent = preso.serie;
    no.querySelector(".cartao-valor").textContent = fmtValor(preso.valor);

    const cronEl = no.querySelector(".cronometro");
    cronEl.dataset.soltaPrevista = preso.solta_prevista || "";

    // Botões com passo assimétrico (diminuir mais fino que aumentar, vindo
    // do backend). Só funcionam se podeEditar.
    no.querySelector(".menos").addEventListener("click", () => ajustar(preso.id, -ajusteMenosMinutos));
    no.querySelector(".mais").addEventListener("click", () => ajustar(preso.id, +ajusteMaisMinutos));
    no.querySelector(".btn-soltar").addEventListener("click", () => soltar(preso.id));

    return { no, cronEl };
  }

  function montarCartao(preso) {
    const { no, cronEl } = criarCartao(preso);
    aplicarPermissoesCartao(no);
    grade.appendChild(no);
    // Se o preso já está com o tempo esgotado ao carregar, marca como
    // alarmado para NÃO tocar o alarme na recarga — o som só dispara na
    // transição contando -> zero, não em páginas abertas já atrasadas.
    const restante = segundosRestantes(preso, Date.now());
    const jaExpirado = restante <= 0;
    estado.set(preso.id, { preso, no, cronEl, alarmado: jaExpirado });
    aplicarClasseAviso(preso, cronEl, restante);
  }

  function segundosRestantes(preso, agora) {
    const alvo = parseIso(preso.solta_prevista);
    if (!alvo) return 0;
    // `agora` é lido UMA VEZ por tick e compartilhado entre todos os cartões,
    // garantindo que todos decrementem em sincronia. Usa Math.floor (e não
    // round) para que a virada de segundo ocorra na fronteira exata do real.
    const agoraMs = agora != null ? agora : Date.now();
    return Math.floor((alvo.getTime() - agoraMs) / 1000);
  }

  function aplicarClasseAviso(preso, cronEl, restante) {
    const cartao = estado.get(preso.id)?.no;
    if (!cartao) return;
    if (restante <= 0) {
      cartao.classList.add("alerta");
      cronEl.classList.remove("aviso", "critico");
      cronEl.textContent = "00:00";
    } else {
      cartao.classList.remove("alerta");
      cronEl.classList.remove("aviso", "critico");
      if (restante <= 60) cronEl.classList.add("critico");
      else if (restante <= 300) cronEl.classList.add("aviso");
    }
  }

  // ----- Loop de cronômetros (alinhado à fronteira de cada segundo real) -----
  // O tick é agendado para disparar no instante em que o wall-clock cruza o
  // próximo segundo inteiro (ex.: ...:01.000, ...:02.000). Assim TODOS os
  // cartões decrementam juntos, no exato momento da virada do segundo — e só
  // reescrevemos o texto quando o valor inteiro de fato muda.
  function tick() {
    const agora = Date.now();
    for (const [id, st] of estado) {
      const restante = segundosRestantes(st.preso, agora);
      const txt = fmtMmSs(restante);
      if (txt !== st.ultimoTxt) {
        st.cronEl.textContent = txt;
        st.ultimoTxt = txt;
      }
      const chegouZero = restante <= 0;
      const jaAlarmado = st.alarmado;
      if (chegouZero && !jaAlarmado && !recemCarregado()) {
        st.alarmado = true;
        aplicarClasseAviso(st.preso, st.cronEl, restante);
        tocarAlarme(); // toca uma vez por aluno
      } else if (!chegouZero && jaAlarmado) {
        st.alarmado = false; // se ajustou +1, permite alarmar de novo depois
      }
      if (!chegouZero) aplicarClasseAviso(st.preso, st.cronEl, restante);
    }
    // Agenda o próximo tick para a próxima fronteira de segundo.
    setTimeout(tick, 1000 - (Date.now() % 1000));
  }
  setTimeout(tick, 0);

  // ----- Ações de backend -----
  async function postJson(url, body) {
    const fd = new FormData();
    if (body) for (const k in body) fd.append(k, body[k]);
    const resp = await fetch(url, {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken },
      body: fd,
    });
    // login_required responde com 302 -> GET /login/; o fetch segue o redirect
    // e chega num HTML 200. Detectamos e mandamos o usuário logar de novo.
    if (resp.redirected) {
      const err = new Error("Sessão expirada");
      err.sessaoExpirada = true;
      throw err;
    }
    return resp.json();
  }

  function exigirLogin() {
    // Avisa e manda para a tela de login (preservando o destino atual).
    if (confirm("Sua sessão expirou. Faça login novamente para continuar.")) {
      const next = encodeURIComponent(location.pathname + location.search);
      location.href = urlLogin + "?next=" + next;
    }
  }

  async function ajustar(id, delta) {
    const st = estado.get(id);
    if (!st) return;
    if (!podeEditar) { exigirLogin(); return; }

    // Atualização otimista: move alvo, tempo e valor ANTES da resposta.
    // Diminuir tempo (delta < 0) é cortesia — não mexe no valor já cobrado
    // nem no total. Só aumentar (delta > 0) soma mais um incremento pago.
    const valorAntes = Number(st.preso.valor) || 0;
    const tempoNovo = Math.max(0, (Number(st.preso.tempo_minutos) || 0) + delta);
    const valorNovo = delta > 0
      ? valorAntes + (delta / PRECO_INCREMENTO_MINUTOS) * PRECO_POR_INCREMENTO
      : valorAntes;

    const alvo = parseIso(st.preso.solta_prevista);
    if (alvo) {
      alvo.setMinutes(alvo.getMinutes() + delta);
      st.preso.solta_prevista = alvo.toISOString();
    }
    st.preso.tempo_minutos = tempoNovo;
    st.preso.valor = valorNovo;
    st.alarmado = false;
    st.no.querySelector(".cartao-valor").textContent = fmtValor(valorNovo);

    try {
      const data = await postJson(urlPorId(urlAjustarTpl, id), { delta: String(delta) });
      if (data.ok && data.preso) {
        st.preso = data.preso;
        st.alarmado = false;
        st.no.querySelector(".cartao-valor").textContent = fmtValor(data.preso.valor);
      }
    } catch (e) {
      // Em caso de falha, o próximo polling (aplicarSnapshot) reescreve o
      // card com os valores autoritativos.
      console.warn("Ajuste falhou:", e);
      if (e.sessaoExpirada) exigirLogin();
    }
  }

  async function soltar(id) {
    const st = estado.get(id);
    if (!st) return;
    if (!podeEditar) { exigirLogin(); return; }
    try {
      const data = await postJson(urlPorId(urlSoltarTpl, id));
      if (data.ok) {
        removerCartao(id);
        atualizaStatsOtimistaAposSoltar();
      }
    } catch (e) {
      console.warn("Soltar falhou:", e);
      if (e.sessaoExpirada) exigirLogin();
    }
  }

  function atualizaStatsOtimistaAposSoltar() {
    const qtd = estado.size;
    statPresos.textContent = String(qtd);
    toggleVazio();
  }

  function removerCartao(id) {
    const st = estado.get(id);
    if (!st) return;
    st.no.remove();
    estado.delete(id);
    toggleVazio();
  }

  function toggleVazio() {
    if (vazio) vazio.hidden = estado.size > 0;
  }

  // Medalhas dos 3 primeiros colocados (classe CSS + emoji).
  const MEDALHAS = [
    { classe: "ouro", emoji: "🥇" },
    { classe: "prata", emoji: "🥈" },
    { classe: "bronze", emoji: "🥉" },
  ];

  // Reconstrói a lista do ranking lateral (top presos por tempo, soltos ou
  // não). Lista pequena — mais simples recriar do zero a cada snapshot do
  // que fazer diffing como na grade principal.
  function renderRanking(lista) {
    if (!rankingLista) return;
    rankingLista.textContent = "";
    if (!lista || lista.length === 0) {
      const li = document.createElement("li");
      li.className = "ranking-vazio";
      li.textContent = "Ninguém cadastrado ainda.";
      rankingLista.appendChild(li);
      return;
    }
    lista.forEach((preso, i) => {
      const medalha = MEDALHAS[i];
      const li = document.createElement("li");
      li.className = "ranking-item"
        + (medalha ? " " + medalha.classe : "")
        + (preso.is_solto ? " solto" : "");

      const pos = document.createElement("span");
      pos.className = "ranking-pos";
      pos.textContent = medalha ? medalha.emoji : (i + 1) + "º";

      const info = document.createElement("span");
      info.className = "ranking-info";
      const nome = document.createElement("span");
      nome.className = "ranking-nome";
      nome.textContent = preso.nome;
      const serie = document.createElement("span");
      serie.className = "ranking-serie";
      serie.textContent = preso.serie;
      info.append(nome, serie);

      const tempo = document.createElement("span");
      tempo.className = "ranking-tempo";
      tempo.textContent = preso.tempo_minutos + " min";

      li.append(pos, info, tempo);
      rankingLista.appendChild(li);
    });
  }

  // ----- Sincronização periódica (polling) -----
  function aplicarSnapshot(data) {
    // Atualiza permissão de edição (pode mudar se a sessão expirar a meio
    // painél, ou se o usuário fizer login em outra aba).
    if (typeof data.pode_editar === "boolean" && data.pode_editar !== podeEditar) {
      podeEditar = data.pode_editar;
      for (const [, st] of estado) aplicarPermissoesCartao(st.no);
    }

    const idsVivos = new Set(data.presos.map((p) => p.id));

    // Remove cartões que já não estão presos.
    for (const id of [...estado.keys()]) {
      if (!idsVivos.has(id)) removerCartao(id);
    }

    // Adiciona/atualiza os que existem.
    for (const preso of data.presos) {
      const st = estado.get(preso.id);
      if (!st) {
        montarCartao(preso);
      } else {
        // Atualiza nome/série/valor caso tenham mudado.
        if (st.preso.solta_prevista !== preso.solta_prevista) {
          // Se o servidor mudou o alvo (ex.: outro dispositivo ajustou),
          // atualiza mas NÃO reseta alarmado para não reAlarmar o que acabou de zerar.
        }
        st.preso = preso;
        st.no.querySelector(".cartao-nome").textContent = preso.nome;
        st.no.querySelector(".cartao-serie").textContent = preso.serie;
        st.no.querySelector(".cartao-valor").textContent = fmtValor(preso.valor);
        st.cronEl.dataset.soltaPrevista = preso.solta_prevista || "";
      }
    }

    // Stats
    if (statPresos) statPresos.textContent = String(data.qtd_presos);
    toggleVazio();
    renderRanking(data.ranking);
  }

  async function sincronizar() {
    try {
      const resp = await fetch(urlPainelJson, { headers: { "Accept": "application/json" } });
      const data = await resp.json();
      aplicarSnapshot(data);
    } catch (e) {
      console.warn("Sincronização falhou:", e);
    }
  }

  // ----- Inicialização -----
  for (const p of presosIniciais) montarCartao(p);
  toggleVazio();

  // Polling a cada 1.5s: detecta novos presos / soltos feitos em outros
  // dispositivos com atraso baixo o bastante para parecer instantâneo.
  // (Cobertura extra — os cronômetros não dependem dele.)
  setInterval(sincronizar, 1500);
  // Sincroniza imediatamente para pegar o estado mais atual.
  sincronizar();
})();