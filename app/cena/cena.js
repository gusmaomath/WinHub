// Desenha a cena de um monitor. A mesma página serve a área de trabalho e a prévia editável,
// por isso o que aparece no editor é o que vai para a tela.
"use strict";
const parametros = new URLSearchParams(location.search);
const editando = parametros.has("editar");
const $ = id => document.getElementById(id);
let chegaram = false;
let cena = {elementos: [], fundo: null}, marcado = null, vivos = {}, arrastando = null, pausado = false;
const fontesCarregadas = new Set();
const VARIAVEIS = ["Orbitron.ttf", "Quicksand.ttf", "Montserrat.ttf", "Comfortaa.ttf"];  // têm vários pesos

function no(tag, classe, texto) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto !== undefined) e.textContent = tr(texto);
  return e;
}

function familia(nome) {
  // fontes importadas ou que vêm com o programa: "arquivo:nome.ttf"
  if (nome && nome.startsWith("arquivo:")) {
    const arquivo = nome.slice(8), apelido = "f_" + arquivo.replace(/\W/g, "_");
    if (!fontesCarregadas.has(apelido)) {
      fontesCarregadas.add(apelido);
      new FontFace(apelido, `url("../fontes/${encodeURIComponent(arquivo)}")`,
                   VARIAVEIS.includes(arquivo) ? {weight: "100 900"} : {}).load()
        .then(f => document.fonts.add(f)).catch(() => fontesCarregadas.delete(apelido));
    }
    return `"${apelido}","Segoe UI"`;
  }
  return `"${(nome || "Segoe UI").replace(/"/g, "")}","Segoe UI"`;
}

function desenharFundo() {
  const f = cena.fundo, caixa = $("fundo");
  const chave = f ? f.tipo + f.url : "";
  if (caixa.dataset.chave !== chave) {
    caixa.dataset.chave = chave;
    caixa.replaceChildren();
    if (f && f.tipo === "animado") {
      if (Animados.temas.includes(f.url)) caixa.append(Animados.criar(f.url, () => pausado));
    } else if (f && f.tipo !== "aovivo") {
      const m = document.createElement(f.tipo === "video" ? "video" : f.tipo === "web" ? "iframe" : "img");
      if (f.tipo === "video") { m.autoplay = m.loop = m.muted = m.playsInline = true; }
      if (f.tipo === "web") m.sandbox = "allow-scripts allow-same-origin";  // outra origem (localhost)
      m.src = f.url;
      caixa.append(m);
    }
  }
  document.documentElement.classList.toggle("aovivo", !!f && f.tipo === "aovivo");
  const m = caixa.firstElementChild, a = (f && f.ajustes) || {};
  $("tom").style.background = a.tom || "transparent";
  $("tom").style.opacity = (a.tomForca || 0) / 100;
  if (!m) return;
  m.style.objectFit = cena.encaixe || "cover";
  m.style.objectPosition = `${cena.px}% ${cena.py}%`;
  m.style.transformOrigin = `${cena.px}% ${cena.py}%`;
  m.style.transform = `scale(${cena.zoom || 1})`;
  m.style.filter = `brightness(${a.brilho ?? 100}%) contrast(${a.contraste ?? 100}%) ` +
    `saturate(${a.saturacao ?? 100}%) blur(${(a.desfoque || 0) / 10}vmin)`;
  if (m.tagName === "CANVAS") {
    m.dataset.velocidade = (a.velocidade || 100) / 100;
    m.opcoes = a.opcoes;
    m.dataset.sujo = "1";
  }
  if (m.tagName === "VIDEO") {
    m.playbackRate = (a.velocidade || 100) / 100;
    m.defaultPlaybackRate = m.playbackRate;
    if (pausado) m.pause();
  }
}

// ---------- relógio: cada linha (dia, data, hora) tem estilo próprio ----------

function relogio(e, caixa) {
  const agora = new Date(), alinhar = e.alinhar || "centro";
  const pilha = no("div", "partes " + alinhar);
  pilha.style.gap = (e.entre ?? .1) * .3 + "em";
  for (const p of partesDe(e)) {
    if (p.ligado === false) continue;
    const l = no("div", p.tipo === "hora" ? "hora" : "");
    const t = no("span", "", textoDaParte(p, e.idioma || "pt-BR", agora));
    l.style.fontSize = (p.tamanho ?? 1) + "em";  // na linha, para ela ter a altura da própria letra
    if (p.fonte) t.style.fontFamily = familia(p.fonte);
    if (p.cor) t.style.color = p.cor;
    t.style.fontWeight = e.peso || p.peso || 400;
    const espaco = (p.espaco || 0) + (e.espaco || 0);
    if (espaco) {
      t.style.letterSpacing = espaco + "em";
      if (alinhar !== "esquerda") t.style.marginRight = -espaco + "em";  // o espaço sobraria depois da última letra
    }
    l.append(t);
    pilha.append(l);
  }
  caixa.append(pilha);
}

// gotinha no lugar da palavra, desenhada na cor do texto
function umidade(valor) {
  const linha = no("div", "menor umidade");
  linha.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.2C8 1.2 3 7 3 10.3a5 5 0 0 0 10 0C13 7 8 1.2 8 1.2Z"/></svg>';
  linha.title = tr("Umidade");
  linha.append(valor + "%");
  return linha;
}

function conteudo(e, caixa) {
  if (e.tipo === "relogio") relogio(e, caixa);
  else if (e.tipo === "sistema") Paineis.sistema(e, caixa, vivos.sistema);
  else if (e.tipo === "mercado") Paineis.mercado(e, caixa, vivos.mercado);
  else if (e.tipo === "clima") {
    const c = vivos.clima;
    caixa.append(no("div", "hora", c ? c.temperatura + "°" : "--°"),
                 no("div", "menor", c ? `${tr(c.texto)} ${tr("em")} ${c.cidade}` : !chegaram || "clima" in vivos ? "Carregando…" : "Escolha a cidade nos ajustes do widget"));
    if (e.umidade !== false && c && c.umidade != null) caixa.append(umidade(c.umidade));
  } else if (e.tipo === "texto") {
    caixa.textContent = e.texto || tr("Seu texto");
    caixa.style.whiteSpace = "pre";
  } else if (e.tipo === "imagem") {
    const i = no("img");
    i.src = e.url || "";
    i.style.width = e.tamanho + "vmin";
    caixa.append(i);
  } else if (e.tipo === "midia") {
    const m = vivos.midia, l = no("div", "musica"), t = no("div");
    if (m && m.capa) { const i = no("img"); i.src = m.capa; l.append(i); }
    t.append(no("div", "titulo", m ? (m.titulo || "Sem título").slice(0, 34) : "Nada tocando"),
             no("div", "menor artista", m ? m.artista : "Mídia"), no("div", "", "⏮  ⏯  ⏭"));
    l.append(t);
    caixa.append(l);
  }
}

function estilo(e, caixa) {
  caixa.style.left = e.x + "%";
  caixa.style.top = e.y + "%";
  caixa.style.fontSize = (e.tipo === "imagem" ? 2 : e.tamanho) + "vmin";
  caixa.style.fontFamily = familia(e.fonte);
  // fonte própria de cada texto do widget (o CSS liga cada variável ao seu texto)
  for (const chave of ["temperatura", "descricao", "titulo", "artista", "rotulo", "valor", "detalhe", "variacao"]) {
    const f = e.fontes && e.fontes[chave];
    f ? caixa.style.setProperty("--f-" + chave, familia(f)) : caixa.style.removeProperty("--f-" + chave);
  }
  caixa.style.color = e.cor || "#fff";
  for (const [variavel, valor] of [["--w-destaque", e.destaque], ["--w-rotulo", e.cor_rotulo]])
    valor ? caixa.style.setProperty(variavel, valor) : caixa.style.removeProperty(variavel);
  caixa.style.opacity = e.opacidade ?? 1;
  // letras
  const s = caixa.style;
  s.letterSpacing = e.espaco ? e.espaco + "em" : "";
  s.wordSpacing = e.palavras ? e.palavras + "em" : "";
  s.lineHeight = e.linha || "";
  s.fontWeight = e.peso || "";
  s.fontStyle = e.italico ? "italic" : "";
  s.textTransform = e.maiusculas ? "uppercase" : "";
  s.webkitTextStroke = e.contorno ? `${e.contorno * .008}em ${e.contorno_cor || "#000000"}` : "";
  s.textShadow = e.brilho ? `0 0 ${e.brilho * .006}em ${e.brilho_cor || "#00a799"},0 0 ${e.brilho * .015}em ${e.brilho_cor || "#00a799"}` : "";
  s.transform = `translate(-50%,-50%) rotate(${e.rotacao || 0}deg)`;
  // caixa com tamanho próprio (% do monitor)
  s.width = e.largura ? e.largura + "vw" : "";
  s.height = e.altura ? e.altura + "vh" : "";
  caixa.classList.toggle("larga", !!e.largura);
  caixa.classList.toggle("alta", !!e.altura);
}

// o widget inteiro fica dentro da tela, mesmo que a posição guardada o empurre para fora
function encaixar(caixa, e) {
  const meio = (pos, tamanho, total) => tamanho >= total ? total / 2 : Math.min(total - tamanho / 2, Math.max(tamanho / 2, pos / 100 * total));
  if (!caixa.offsetWidth || e.rotacao || (e.tipo !== "sistema" && e.tipo !== "mercado" && !e.largura && !e.altura)) return;  // texto e imagem podem sair da tela de propósito
  caixa.style.left = meio(e.x, caixa.offsetWidth, innerWidth) + "px";
  caixa.style.top = meio(e.y, caixa.offsetHeight, innerHeight) + "px";
}

// ---------- fundo dos widgets ----------

const tamanhos = new ResizeObserver(lista => lista.forEach(x => {
  encaixar(x.target, x.target.dados);
  Molduras.lente(x.target, x.target.dados.id, Molduras.de(x.target.dados));
}));

function desenharElementos() {
  tamanhos.disconnect();
  for (const [id, lista] of [["camadas", (cena.fundo && cena.fundo.camadas) || []], ["elementos", cena.elementos]]) {
    $(id).replaceChildren(...lista.map(e => {
      const caixa = no("div", "el " + e.tipo + (e.sombra === false ? "" : " sombra") +
                       (e.id === marcado ? " marcado" : "") + (/^#f{3,6}$/i.test(e.cor || "#fff") ? " cor-padrao" : ""));
      caixa.dataset.id = e.id;
      estilo(e, caixa);
      const moldura = Molduras.de(e);
      Molduras.aplicar(caixa, moldura);
      conteudo(e, caixa);
      if (editando && e.id === marcado && e.tipo !== "midia") caixa.append(...alcas());
      caixa.dados = e;
      tamanhos.observe(caixa);  // avisa quando ganha tamanho: aí encaixa na tela e aplica a lente
      return caixa;
    }));
  }
}

// canto: cresce tudo junto; lado e baixo: só a caixa
const alcas = () => ["alca", "alca lado", "alca baixo"].map(c => no("div", c));

const MUDAM = ["relogio", "sistema", "clima", "mercado", "midia"];

function atualizarVivos() {
  for (const e of [...((cena.fundo && cena.fundo.camadas) || []), ...cena.elementos]) {
    const caixa = MUDAM.includes(e.tipo) && document.querySelector(`.el[data-id="${e.id}"]`);
    if (!caixa) continue;
    const novo = no("div");
    conteudo(e, novo);
    if (caixa.querySelector(".alca")) novo.append(...alcas());
    if (novo.innerHTML !== caixa.innerHTML) caixa.replaceChildren(...novo.childNodes);
  }
}

// os efeitos do próprio fundo (feitos no Editor) somam com as camadas do monitor
function todosOsEfeitos() {
  const a = (cena.fundo && cena.fundo.ajustes) || {};
  return [...(a.efeitos || a.luzes || []), ...(cena.efeitos || [])];
}
const todasAsLuzes = () => todosOsEfeitos().filter(e => e.tipo === "iluminacao" && e.ligado);
function desenharImagem() {
  Imagem.definir($("fundo"), todosOsEfeitos(), () => pausado);
}

// onde a imagem do fundo cai na tela (encaixe, enquadramento e zoom): a posição da luz é medida nela
function quadroDaImagem() {
  const m = $("fundo").firstElementChild;
  if (!m) return null;
  const l = m.videoWidth || m.naturalWidth || (m.tagName === "CANVAS" && m.width), a = m.videoHeight || m.naturalHeight || (m.tagName === "CANVAS" && m.height);
  if (!l || !a) return null;
  const W = innerWidth, H = innerHeight, px = (cena.px ?? 50) / 100, py = (cena.py ?? 50) / 100, z = cena.zoom || 1;
  const encaixe = cena.encaixe || "cover";
  const k = encaixe === "contain" ? Math.min(W / l, H / a) : encaixe === "none" ? 1 : Math.max(W / l, H / a);
  const kx = encaixe === "fill" ? W / l : k, ky = encaixe === "fill" ? H / a : k;
  return {x: W * px + z * ((W - l * kx) * px - W * px), y: H * py + z * ((H - a * ky) * py - H * py), l: l * kx * z, a: a * ky * z};
}

// alças para arrastar cada ponto de luz (só na prévia)
function desenharLuzes() {
  let caixa = $("luzes");
  if (!caixa) { caixa = no("div"); caixa.id = "luzes"; document.body.append(caixa); }
  const q = quadroDaImagem(), luzes = todasAsLuzes();
  const m = $("fundo").firstElementChild;
  if (!q && m && luzes.length && !m.dataset.esperando) {  // a imagem ainda está carregando
    m.dataset.esperando = "1";
    m.addEventListener(m.tagName === "VIDEO" ? "loadeddata" : "load", desenharLuzes, {once: true});
  }
  caixa.replaceChildren(...(q ? luzes : []).map(e => {
    const i = no("div", "luz");
    i.dataset.id = e.id;
    i.style.left = q.x + q.l * e.ax / 100 + "px";
    i.style.top = q.y + q.a * e.ay / 100 + "px";
    i.style.background = e.cor;
    return i;
  }));
}

function aplicar(nova) {
  cena = nova && nova.elementos ? nova : {elementos: [], fundo: null};
  desenharFundo();
  if (editando) {
    document.body.classList.toggle("camadas", !!cena.editarCamadas);
    document.body.style.setProperty("--inverso", cena.inverso || 1);  // alças do mesmo tamanho na tela
  }
  if (!arrastando) desenharElementos();
  for (const [id, frente] of [["efeitos_atras", false], ["efeitos_frente", true]])
    Efeitos.definir($(id), todosOsEfeitos().filter(e => !!e.frente === frente), () => pausado);
  desenharImagem();
  if (editando) desenharLuzes();
  buscar();
}

function pausar(p) {
  pausado = p;
  const v = document.querySelector("#fundo video");
  if (v) p ? v.pause() : v.play().catch(() => {});
  if (!p) { desenharElementos(); buscar(); }  // volta já com a hora certa
}

async function buscar() {
  const tipos = [...new Set([...cena.elementos, ...((cena.fundo && cena.fundo.camadas) || [])].map(e => e.tipo))]
    .filter(t => ["sistema", "clima", "mercado", "midia"].includes(t));
  // pausado não consulta mais, a não ser que ainda falte algo chegar (o clima leva alguns segundos)
  const falta = !chegaram || vivos.clima === null || (vivos.sistema && vivos.sistema.gpu === null) ||
    Object.values(vivos.mercado || {}).includes(null);
  if (!tipos.length || (pausado && !falta)) return;
  try {
    vivos = await (await fetch("../dados?" + tipos.join(","), {cache: "no-store"})).json();
    if ((!chegaram || pausado) && !arrastando) atualizarVivos();  // mostra mesmo com o monitor coberto
    chegaram = true;
  } catch (erro) { console.error(erro); }
}

setInterval(() => { if (!arrastando && !pausado) atualizarVivos(); }, 1000);
setInterval(buscar, 1500);

// ---------- edição (só na prévia) ----------

const avisar = dados => parent.postMessage(dados, "*");
const limitar = (v, a, b) => Math.min(b, Math.max(a, v));

function iniciarEdicao() {
  document.body.classList.add("editando");
  addEventListener("pointerdown", ev => {
    if (ev.target.classList.contains("luz")) {
      const luz = todasAsLuzes().find(x => x.id === ev.target.dataset.id);
      if (luz) arrastando = {luz, x0: ev.clientX, y0: ev.clientY};
      return;
    }
    const caixa = ev.target.closest(".el");
    const lista = caixa && (caixa.parentElement.id === "camadas" ? cena.fundo.camadas : cena.elementos);
    const e = caixa && lista.find(x => x.id === caixa.dataset.id);
    if (e && !e.fixo) {
      const redimensionar = ev.target.classList.contains("alca");
      if (marcado !== e.id) { marcado = e.id; avisar({tipo: "selecionar", id: e.id}); desenharElementos(); }
      const eixo = ev.target.classList.contains("lado") ? "largura" : ev.target.classList.contains("baixo") ? "altura" : "";
      arrastando = {e, redimensionar, eixo, x0: ev.clientX, y0: ev.clientY, ex: e.x, ey: e.y, t: e.tamanho,
                    l: caixa.offsetWidth / innerWidth * 100, a: caixa.offsetHeight / innerHeight * 100};
    } else {
      avisar({tipo: "selecionar", id: null});  // mesmo sem nada marcado: é este clique que escolhe o monitor
      if (marcado) { marcado = null; desenharElementos(); }
      if (cena.fundo && !cena.editarCamadas) arrastando = {fundo: true, x0: ev.clientX, y0: ev.clientY, ex: cena.px, ey: cena.py};
    }
  });
  addEventListener("pointermove", ev => {
    const a = arrastando;
    if (!a) return;
    const dx = (ev.clientX - a.x0) / innerWidth * 100, dy = (ev.clientY - a.y0) / innerHeight * 100;
    if (!a.mexeu && Math.hypot(ev.clientX - a.x0, ev.clientY - a.y0) < 3) return;
    a.mexeu = true;
    if (a.luz) {
      a.luz = todasAsLuzes().find(x => x.id === a.luz.id) || a.luz;  // a cena pode ter chegado de novo no meio do arraste
      const q = quadroDaImagem();
      if (!q) return;
      a.luz.ax = +limitar((ev.clientX - q.x) / q.l * 100, 0, 100).toFixed(2);
      a.luz.ay = +limitar((ev.clientY - q.y) / q.a * 100, 0, 100).toFixed(2);
      desenharImagem();
      desenharLuzes();
      return;
    }
    if (a.fundo) {
      cena.px = limitar(a.ex - dx, 0, 100);
      cena.py = limitar(a.ey - dy, 0, 100);
      desenharFundo();
      desenharLuzes();
      return;
    }
    const caixa = document.querySelector(`.el[data-id="${a.e.id}"]`);
    if (a.eixo) {
      const medida = v => +limitar(v, 2, 100).toFixed(2);
      // a caixa cresce para os dois lados (o centro fica), por isso o dobro
      const nova = medida(a[a.eixo === "largura" ? "l" : "a"] + 2 * (a.eixo === "largura" ? dx : dy));
      a.e[a.eixo] = nova;
      if (a.e.travado) {
        const escala = nova / a[a.eixo === "largura" ? "l" : "a"];
        const outro = a.eixo === "largura" ? "altura" : "largura";
        a.e[outro] = medida(a[outro === "largura" ? "l" : "a"] * escala);
      }
      estilo(a.e, caixa);
    } else if (a.redimensionar) {
      a.e.tamanho = +limitar(a.t * (1 + (dx + dy) / 25), 0.8, 90).toFixed(2);
      const escala = a.e.tamanho / a.t;  // o canto é proporcional: a caixa acompanha as letras
      for (const [chave, base] of [["largura", a.l], ["altura", a.a]]) {
        if (!a.e[chave]) continue;
        a.base = a.base || {largura: a.e.largura, altura: a.e.altura};
        a.e[chave] = +limitar(a.base[chave] * escala, 2, 100).toFixed(2);
      }
      estilo(a.e, caixa);
      if (a.e.tipo === "imagem") caixa.querySelector("img").style.width = a.e.tamanho + "vmin";
    } else {
      let x = limitar(a.ex + dx, 0, 100), y = limitar(a.ey + dy, 0, 100);
      const centroX = Math.abs(x - 50) < 1.2, centroY = Math.abs(y - 50) < 1.2;
      if (centroX) x = 50;
      if (centroY) y = 50;
      $("guia_v").style.display = centroX ? "block" : "none";
      $("guia_h").style.display = centroY ? "block" : "none";
      a.e.x = +x.toFixed(2);
      a.e.y = +y.toFixed(2);
      estilo(a.e, caixa);
    }
  });
  addEventListener("pointerup", () => {
    const a = arrastando;
    arrastando = null;
    $("guia_v").style.display = $("guia_h").style.display = "none";
    if (!a || !a.mexeu) return;
    if (a.luz) return avisar({tipo: "luz", id: a.luz.id, ax: a.luz.ax, ay: a.luz.ay});
    if (a.fundo) avisar({tipo: "enquadrar", px: +cena.px.toFixed(2), py: +cena.py.toFixed(2)});
    else avisar({tipo: "mover", id: a.e.id, x: a.e.x, y: a.e.y, tamanho: a.e.tamanho,
                 largura: a.e.largura || 0, altura: a.e.altura || 0});
    desenharElementos();
  });
  addEventListener("wheel", ev => {
    if (!cena.fundo || cena.editarCamadas) return;
    ev.preventDefault();
    cena.zoom = +limitar((cena.zoom || 1) * (ev.deltaY < 0 ? 1.05 : 1 / 1.05), 1, 4).toFixed(3);
    desenharFundo();
    desenharLuzes();
    avisar({tipo: "zoom", zoom: cena.zoom});
  }, {passive: false});
  addEventListener("keydown", ev => avisar({tipo: "tecla", tecla: ev.key, shift: ev.shiftKey, ctrl: ev.ctrlKey}));
  addEventListener("message", ev => {
    if (ev.source !== parent || !ev.data || ev.data.tipo !== "cena") return;
    marcado = ev.data.marcado;
    aplicar(ev.data.cena);
  });
  addEventListener("dragover", ev => { ev.preventDefault(); avisar({tipo: "arrastando"}); });
  addEventListener("drop", ev => ev.preventDefault());
  avisar({tipo: "pronto"});
}

if (editando) iniciarEdicao();
else fetch("../cena.json?" + parametros.get("tela"), {cache: "no-store"}).then(r => r.json()).then(aplicar);
