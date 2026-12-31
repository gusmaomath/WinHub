"use strict";
const $ = id => document.getElementById(id);
const NOMES = {relogio: "Relógio", sistema: "Computador", clima: "Temperatura", mercado: "Mercado", texto: "Texto", imagem: "Imagem", midia: "Mídia"};
const ICONES = {relogio: "12:00", clima: "23°", sistema: "%", mercado: "▲▼", midia: "♫", texto: "Aa", imagem: "▣"};
window.tr = s => s;  // até o idioma.js chegar
let S = null, monitor = null, selecionado = null, editando = null, historico = [];
const quadros = new Map();  // id do monitor -> {caixa, iframe, pronto}
let edQuadro = null, edMarcado = null, temporizador = null, edTemporizador = null;

// ---------- utilidades ----------

function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  for (let [k, v] of Object.entries(props)) {
    if (k === "textContent" || k === "title" || k === "placeholder" || k === "label") v = tr(v);
    if (k === "classe") e.className = v;
    else if (k in e) e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...filhos.filter(f => f !== null && f !== undefined && f !== false).map(f => typeof f === "string" ? tr(f) : f));
  return e;
}
function avisar(texto) {
  $("aviso").textContent = tr(texto);
  $("aviso").classList.add("visivel");
  clearTimeout(avisar.t);
  avisar.t = setTimeout(() => $("aviso").classList.remove("visivel"), 3200);
}
async function chamar(nome, ...args) {
  try { return await pywebview.api[nome](...args); }
  catch (e) { avisar(e.message || String(e)); throw e; }
}
const copia = v => JSON.parse(JSON.stringify(v));
const novoId = () => Math.random().toString(16).slice(2, 12);
const item = id => S.biblioteca.find(i => i.id === id);
const nomeDe = i => i.incluido ? i.nome : i.nome + "\u200b";  // nome dado pela pessoa não se traduz

// Confirmação padrão: título, frase e dois botões. Devolve true só no botão da direita.
function perguntar(titulo, frase, ok = "Confirmar", perigo = false) {
  const d = el("dialog", {}, el("form", {method: "dialog"}, el("h2", {textContent: titulo}), el("p", {classe: "fraco", textContent: frase}),
    el("div", {classe: "dialogo-botoes"}, el("button", {value: "nao", textContent: "Cancelar"}),
      el("button", {value: "sim", textContent: ok, classe: perigo ? "perigo" : "primario"}))));
  document.body.append(d);
  d.showModal();
  return new Promise(fim => d.onclose = () => { d.remove(); fim(d.returnValue === "sim"); });
}
function campo(rotulo, controle) { return el("div", {classe: "campo"}, el("span", {textContent: rotulo}), controle); }
// rótulo em cima e controle na largura toda, para o que não cabe ao lado
function empilhado(rotulo, controle) { const c = campo(rotulo, controle); c.classList.add("empilhado"); return c; }
// o seletor de cor manda dezenas de avisos por segundo: aplica o mais recente, sem fazer fila
function aoMexer(entrada, aplicar) {
  let marcado = false;
  entrada.oninput = () => {
    if (marcado) return;
    marcado = true;
    setTimeout(() => { marcado = false; aplicar(); }, 60);
  };
}
function faixa(rotulo, valor, min, max, passo, aoMudar) {
  const i = el("input", {type: "range", min, max, step: passo});
  i.value = valor;
  // ao lado, o valor em número: a barra serve para chegar perto, a caixa para acertar em cheio
  const n = el("input", {type: "number", min, max, step: passo});
  const curto = v => Math.round(v * 100) / 100;
  n.value = curto(valor != null && isFinite(valor) ? +valor : +i.value);
  aoMexer(i, () => aoMudar(+i.value));
  i.addEventListener("input", () => n.value = curto(+i.value));
  n.onchange = () => {  // Enter, setas da caixa ou sair dela; digitar pela metade não aplica nada
    if (n.value === "" || !isFinite(+n.value)) return n.value = curto(+i.value);
    const v = Math.min(max, Math.max(min, +n.value));
    n.value = curto(v);
    i.value = v;
    aoMudar(v);
  };
  return campo(rotulo, el("span", {classe: "regulavel"}, i, n));
}
function marca(rotulo, valor, aoMudar) {
  const i = el("input", {type: "checkbox", checked: !!valor});
  i.onchange = () => aoMudar(i.checked);
  return campo(rotulo, i);
}
function escolha(rotulo, opcoes, valor, aoMudar) {
  if (opcoes.length >= 2 && opcoes.length <= 3 && opcoes.reduce((n, o) => n + String(o[1]).length, 0) <= 26) {
    const grupo = el("div", {classe: "segmentos"}, ...opcoes.map(([v, t]) => el("button", {textContent: t,
      classe: String(v) === String(valor ?? "") ? "ativo" : "", onclick: ev => {
        grupo.querySelectorAll("button").forEach(b => b.classList.toggle("ativo", b === ev.currentTarget));
        aoMudar(String(v));
      }})));
    // opções compridas não cabem ao lado do rótulo (vale o texto já traduzido)
    return opcoes.map(o => tr(o[1])).join("").length > 14 ? empilhado(rotulo, grupo) : campo(rotulo, grupo);
  }
  const s = el("select", {}, ...opcoes.map(([v, t]) => new Option(tr(t), v)));
  s.value = valor ?? "";
  s.onchange = () => aoMudar(s.value);
  return campo(rotulo, s);
}
function botao(texto, acao, classe = "") { return el("button", {textContent: texto, classe, onclick: acao}); }

// ---------- cena ----------

function fundoDe(i) { return i && i.existe ? {tipo: i.tipo, url: i.url, ajustes: i.ajustes, camadas: i.camadas} : null; }

function cenaDe(m) {
  const t = S.telas[m.id];
  let fundo = fundoDe(item(t.fundo));
  if (!fundo && S.fundo_windows[m.id]) fundo = {tipo: "imagem", url: S.fundo_windows[m.id], ajustes: {}, camadas: []};
  const elementos = copia(t.elementos);
  if (S.midia.ligado && (S.midia.monitor || S.monitores[0].id) === m.id) {
    const w = 340 * m.escala, h = 120 * m.escala;
    const x = S.midia.x ?? m.largura - w - 24 * m.escala, y = S.midia.y ?? m.altura - h - 80 * m.escala;
    elementos.push({id: "midia", tipo: "midia", x: (x + w / 2) / m.largura * 100, y: (y + h / 2) / m.altura * 100,
      tamanho: 14 * m.escala / Math.min(m.largura, m.altura) * 100, cartao: true, cor: "#ffffff"});
  }
  if (fundo && fundo.tipo === "aovivo")  // na prévia, o papel do Windows mostra o que ficaria por baixo
    fundo = S.fundo_windows[m.id] ? {tipo: "imagem", url: S.fundo_windows[m.id], ajustes: {}, camadas: []} : null;
  return {encaixe: t.encaixe, zoom: t.zoom, px: t.px, py: t.py, fundo, elementos, efeitos: copia(t.efeitos || [])};
}

function ajustarQuadro(iframe, m, largura) {
  const w = m.largura / m.escala, h = m.altura / m.escala, k = largura / w;
  Object.assign(iframe.style, {width: w + "px", height: h + "px", transformOrigin: "0 0", transform: `scale(${k})`});
  return 1 / k;
}

function enviar(quadro, cena, marcado) {
  cena.inverso = quadro.inverso || 1;
  if (quadro.pronto) quadro.iframe.contentWindow.postMessage({tipo: "cena", cena, marcado}, "*");
}
function atualizarPrevias() {
  for (const m of S.monitores) {
    const q = quadros.get(m.id);
    if (!q) continue;
    enviar(q, cenaDe(m), monitor === m.id ? selecionado : null);
    q.caixa.classList.toggle("ativo", monitor === m.id);
  }
}

// ---------- aba Telas ----------

function montarPalco() {
  const palco = $("palco"), ms = S.monitores;
  const assinatura = ms.map(m => [m.id, m.x, m.y, m.largura, m.altura].join()).join("|");
  if (palco.dataset.assinatura !== assinatura) {
    palco.dataset.assinatura = assinatura;
    palco.replaceChildren();
    quadros.clear();
    ms.forEach((m, n) => {
      const iframe = el("iframe", {src: S.cena_url});
      const rotulo = el("label", {textContent: `Monitor ${n + 1}${m.principal ? " · principal" : ""} · ${m.largura}×${m.altura}`});
      rotulo.onclick = () => { monitor = m.id; selecionado = null; desenharPainel(); atualizarPrevias(); };
      const caixa = el("div", {classe: "monitor"}, iframe, rotulo);
      palco.append(caixa);
      quadros.set(m.id, {caixa, iframe, pronto: false});
    });
  }
  encaixarPalco();
}

function encaixarPalco() {
  const palco = $("palco"), ms = S.monitores;
  if (!palco.clientWidth || ms.some(m => !quadros.has(m.id))) return;  // ainda abrindo
  const x0 = Math.min(...ms.map(m => m.x)), y0 = Math.min(...ms.map(m => m.y));
  const larg = Math.max(...ms.map(m => m.x + m.largura)) - x0, alt = Math.max(...ms.map(m => m.y + m.altura)) - y0;
  const k = Math.min((palco.clientWidth - 70) / larg, (palco.clientHeight - 90) / alt);
  const ox = (palco.clientWidth - larg * k) / 2, oy = (palco.clientHeight - alt * k) / 2 - 8;
  for (const m of ms) {
    const q = quadros.get(m.id), s = q.caixa.style;
    const largura = m.largura * k - 14, altura = largura * m.altura / m.largura;
    q.inverso = ajustarQuadro(q.iframe, m, largura);
    s.left = ox + (m.x - x0) * k + 2 + "px";
    s.top = oy + (m.y - y0) * k + 2 + "px";
    s.width = largura + "px";
    s.height = altura + "px";
  }
}

function lembrar() {
  historico.push(copia(S.telas));
  if (historico.length > 50) historico.shift();
  $("desfazer").disabled = false;
}
function guardar(id = monitor, espera = 250) {
  clearTimeout(temporizador);
  const salvar = () => chamar("salvar_tela", id, S.telas[id]);
  if (!espera) return salvar();
  temporizador = setTimeout(salvar, espera);
}
function mudarTela(funcao, redesenhar = true) {
  lembrar();
  funcao(S.telas[monitor]);
  atualizarPrevias();
  if (redesenhar) desenharPainel();
  guardar();
}
async function desfazer() {
  const anterior = historico.pop();
  if (!anterior) return;
  clearTimeout(temporizador);
  S.telas = anterior;
  for (const id of Object.keys(anterior)) await chamar("salvar_tela", id, anterior[id]);
  selecionado = null;
  $("desfazer").disabled = !historico.length;
  desenharPainel();
  atualizarPrevias();
}

const fonteIncluida = nome => "arquivo:" + nome + ".ttf";
function modelos() {
  const anurati = S.fontes_importadas.find(f => /anurati/i.test(f));
  const parte = (tipo, formato, tamanho, extra = {}) => ({tipo, ligado: true, formato, tamanho, fonte: "", cor: "",
    espaco: 0, peso: 400, caixa: "normal", antes: "", depois: "", acentos: true, ...extra});
  const q = fonteIncluida("Quicksand");
  return [
    ["Amplo", {fonte: q, idioma: "en-US", entre: .5, tamanho: 9, partes: [
      parte("dia", "longo", 1, {fonte: anurati ? "arquivo:" + anurati : fonteIncluida("Michroma"), caixa: "alta", espaco: .45, acentos: false}),
      parte("data", "ponto", .34, {caixa: "alta", depois: ".", espaco: .08, peso: 500}),
      parte("hora", "24", .3, {antes: "- ", depois: " -", espaco: .08, peso: 500})]}],
    ["Clássico", {fonte: fonteIncluida("Montserrat"), idioma: "pt-BR", entre: .1, tamanho: 9, partes: [
      parte("hora", "24", 1, {peso: 200}), parte("data", "longa", .22)]}],
    ["Grande", {fonte: fonteIncluida("BebasNeue"), idioma: "pt-BR", entre: 0, tamanho: 12, partes: [
      parte("dia", "longo", .35, {caixa: "alta", espaco: .35}), parte("hora", "24", 1.6)]}],
    ["Digital", {fonte: fonteIncluida("ShareTechMono"), idioma: "pt-BR", entre: .3, tamanho: 8, partes: [
      parte("hora", "24s", 1), parte("data", "numerica", .28, {espaco: .2})]}],
    ["Elegante", {fonte: fonteIncluida("PoiretOne"), idioma: "pt-BR", entre: .2, tamanho: 9, partes: [
      parte("dia", "simples", .55, {fonte: fonteIncluida("Pacifico")}), parte("hora", "24", 1),
      parte("data", "extenso", .22, {fonte: fonteIncluida("JuliusSansOne"), caixa: "alta", espaco: .3})]}],
    ["Futurista", {fonte: fonteIncluida("Orbitron"), idioma: "pt-BR", entre: .3, tamanho: 9, partes: [
      parte("hora", "24", 1, {peso: 700}), parte("dia", "longo", .2, {caixa: "alta", espaco: .7})]}],
  ];
}

function novoElemento(tipo, extra = {}) {
  return {id: novoId(), tipo, x: 50, y: {relogio: 24, sistema: 70, clima: 46, mercado: 60, texto: 55, imagem: 50}[tipo] || 50,
    tamanho: {relogio: 9, sistema: 1.8, clima: 5, mercado: 1.8, texto: 4, imagem: 20}[tipo], fonte: "Segoe UI", cor: "#ffffff",
    opacidade: 1, cartao: false, sombra: true,
    ...(tipo === "relogio" ? {...copia(modelos()[1][1]), idioma: {en: "en-US", es: "es-ES"}[window.IDIOMA] || "pt-BR"} : {}),  // relógio novo nasce no idioma do programa
    ...(tipo === "sistema" ? {itens: ["cpu", "memoria", "gpu", "gpu_temp"], estilo: "linhas"} : {}),
    ...(tipo === "mercado" ? {ativos: ["dolar", "euro", "btc", "ibov", "selic"], estilo: "lista"} : {}), ...extra};
}
async function adicionar(tipo) {
  let extra = {};
  if (tipo === "midia") {
    S = await chamar("ligar_midia", true, monitor);
    selecionado = "midia";
    return desenharTudo();
  }
  if (tipo === "imagem") {
    const i = await chamar("escolher_imagem");
    if (!i) return;
    extra = {arquivo: i.arquivo, url: i.url};
  }
  const e = novoElemento(tipo, extra);
  selecionado = e.id;
  mudarTela(t => t.elementos.push(e));
}

const nomeDaFonte = f => f.replace(/\.\w+$/, "").replace(/([a-z])([A-Z])/g, "$1 $2");
function seletorDeFonte(valor, aoMudar, rotulo = "Fonte", herdar = false) {
  const s = el("select");
  if (herdar) s.append(new Option(tr("A mesma do widget"), ""));
  const grupo = (titulo, lista) => lista.length && s.append(el("optgroup", {label: titulo},
    ...lista.map(f => new Option(nomeDaFonte(f), "arquivo:" + f))));
  grupo("Importadas", S.fontes_importadas);
  grupo("Vêm com o WinHub", S.fontes_incluidas.filter(f => !S.fontes_importadas.includes(f)));
  s.append(el("optgroup", {label: "Do Windows"}, ...S.fontes.map(f => new Option(f, f))));
  s.value = valor || "";
  s.onchange = () => aoMudar(s.value);
  return campo(rotulo, s);
}

const abertas = new Set(["Blocos individuais", "Largura e altura", "Widgets", "Tipo", "Fundo transparente", "Efeito", "Na área de trabalho", "Proximidade das letras", "Modelos", "Desenho", "Aparência", "Fonte e cor"]);
function secao(titulo, ...partes) {
  const d = el("details", {open: abertas.has(titulo)}, el("summary", {textContent: titulo}), ...partes);
  d.ontoggle = () => d.open ? abertas.add(titulo) : abertas.delete(titulo);
  return d;
}
function seletorDeCor(rotulo, valor, aoMudar) {
  const i = el("input", {type: "color", value: valor || "#ffffff"});
  aoMexer(i, () => aoMudar(i.value));
  return campo(rotulo, i);
}

function miniaturaRelogio(nome, modelo, aoClicar) {
  const b = el("button", {onclick: aoClicar});
  b.style.fontFamily = familiaNoPrograma(modelo.fonte);
  const agora = new Date(2026, 11, 30, 14, 32, 5);
  for (const p of modelo.partes) {
    const d = el("div", {textContent: textoDaParte(p, modelo.idioma, agora)});
    d.style.fontSize = Math.max(8, 17 * p.tamanho * (p.espaco > .3 ? .62 : 1)) + "px";
    d.style.letterSpacing = Math.min(p.espaco, .3) + "em";
    d.style.fontWeight = p.peso;
    if (p.fonte) d.style.fontFamily = familiaNoPrograma(p.fonte);
    b.append(d);
  }
  b.append(el("small", {textContent: nome}));
  return b;
}

const FORMATOS = {
  dia: [["longo", "quarta-feira"], ["simples", "quarta"], ["curto", "qua"]],
  data: [["ponto", "30 dezembro, 2026"], ["extenso", "30 de dezembro"], ["longa", "30 de dezembro de 2026"],
         ["media", "30 de dez."], ["numerica", "30/12/2026"], ["curta", "30/12"]],
  hora: [["24", "14:32"], ["24s", "14:32:05"], ["12", "02:32 PM"], ["12s", "02:32:05 PM"]],
};
const PARTE = {dia: "Dia da semana", data: "Data", hora: "Hora"};
const TEXTOS_DO_WIDGET = {
  clima: [["temperatura", "Temperatura"], ["descricao", "Descrição"]],
  midia: [["titulo", "Nome da música"], ["artista", "Artista"]],
  sistema: [["rotulo", "Nomes"], ["valor", "Valores"], ["detalhe", "Detalhes"]],
  mercado: [["rotulo", "Nomes"], ["valor", "Valores"], ["variacao", "Variação"]],
};

function secoesDoRelogio(e, aplicar, redesenhar) {
  const partes = copia(partesDe(e));
  for (const tipo of ["dia", "data", "hora"]) if (!partes.some(p => p.tipo === tipo))
    partes.push({tipo, ligado: false, formato: FORMATOS[tipo][0][0], tamanho: tipo === "hora" ? 1 : .3});
  const salvar = () => aplicar("partes", copia(partes));
  const blocos = partes.map((p, n) => {
    const muda = (chave, valor) => { p[chave] = valor; salvar(); };
    const liga = el("input", {type: "checkbox", checked: p.ligado !== false});
    liga.onchange = () => { muda("ligado", liga.checked); redesenhar(); };
    const mover = d => { const [x] = partes.splice(n, 1); partes.splice(n + d, 0, x); salvar(); redesenhar(); };
    const topo = el("div", {classe: "parte-topo"}, liga, el("b", {textContent: PARTE[p.tipo]}),
      el("button", {textContent: "↑", title: "Subir", disabled: !n, onclick: () => mover(-1)}),
      el("button", {textContent: "↓", title: "Descer", disabled: n === partes.length - 1, onclick: () => mover(1)}));
    const bloco = el("div", {classe: "parte"}, topo);
    if (p.ligado === false) return bloco;
    const texto = (rotulo, chave) => {
      const i = el("input", {type: "text", value: p[chave] || "", maxLength: 20});
      aoMexer(i, () => muda(chave, i.value));
      return campo(rotulo, i);
    };
    bloco.append(escolha("Formato", FORMATOS[p.tipo], p.formato, v => muda("formato", v)),
      secao("Estilo: " + PARTE[p.tipo],
        seletorDeCor("Cor", p.cor || e.cor, v => muda("cor", v)),
        faixa("Tamanho", p.tamanho ?? 1, 0.1, 3, 0.02, v => muda("tamanho", v)),
        faixa("Peso", p.peso || 400, 100, 900, 100, v => muda("peso", v)),
        escolha("Letras", [["normal", "Normal"], ["alta", "MAIÚSCULAS"], ["baixa", "minúsculas"]], p.caixa || "normal", v => muda("caixa", v)),
        marca("Com acentos", p.acentos !== false, v => muda("acentos", v)),
        texto("Antes", "antes"), texto("Depois", "depois")));
    return bloco;
  });
  // um controle por linha; o ajuste antigo, que valia para todas, é somado a cada uma na primeira mudança
  const proximidade = partes.filter(p => p.ligado !== false).map(p =>
    faixa(PARTE[p.tipo], (p.espaco || 0) + (e.espaco || 0), -0.2, 1.5, 0.01, v => {
      if (e.espaco) {
        for (const q of partes) q.espaco = (q.espaco || 0) + e.espaco;
        aplicar("espaco", 0);
      }
      p.espaco = v;
      salvar();
    }));
  return [
    secao("Proximidade das letras", ...proximidade),
    secao("Modelos", el("div", {classe: "modelos"}, ...modelos().map(([nome, m]) => miniaturaRelogio(nome, m, () => {
      lembrar();
      Object.assign(e, copia(m));
      aplicar("idioma", e.idioma);
      redesenhar();
    })))),
    secao("Dia, data e hora",
      escolha("Idioma", [["pt-BR", "Português"], ["en-US", "Inglês"], ["es-ES", "Espanhol"], ["fr-FR", "Francês"]], e.idioma || "pt-BR", v => aplicar("idioma", v)),
      escolha("Alinhar", [["centro", "Centro"], ["esquerda", "Esquerda"], ["direita", "Direita"]], e.alinhar || "centro", v => aplicar("alinhar", v)),
      faixa("Espaço entre linhas", e.entre ?? .1, 0, 3, 0.05, v => aplicar("entre", v)),
      ...blocos),
  ];
}

const ITENS = [["cpu", "Processador"], ["memoria", "Memória"], ["gpu", "Placa de vídeo"], ["gpu_temp", "Temp. da placa"],
  ["vram", "Memória da placa"], ["disco", "Disco C:"], ["rede", "Rede"], ["ligado", "Tempo ligado"], ["bateria", "Bateria"], ["lixeira", "Lixeira"],
  ["cpu_clock", "Clock do processador"], ["ram_clock", "Clock da memória"], ["gpu_clock", "Clock da placa"], ["vram_clock", "Clock da memória da placa"], ["gpu_watts", "Consumo da placa"], ["gpu_fan", "Ventoinha da placa"], ["disco_atividade", "Disco: atividade"], ["disco_leitura", "Disco: leitura"], ["disco_gravacao", "Disco: gravação"], ["processos", "Processos abertos"], ["ping", "Ping da internet"]];
function secaoDeDesenho(e, aplicar) {
  const pc = e.tipo === "sistema";
  const atual = pc ? (!e.estilo || e.estilo === "barra" ? "linhas" : e.estilo) : e.estilo || "lista";
  return secao("Desenho", el("div", {classe: "ladrilhos largos"}, ...(pc ? Paineis.SISTEMA : Paineis.MERCADO).map(([v, nome]) =>
    ladrilho(nome, atual === v, palco => {
      const amostra = el("span", {classe: "amostra-painel"});
      if (pc) Paineis.sistema({id: "ex" + v, estilo: v, itens: ["cpu", "memoria"], historia: HISTORIA_EXEMPLO}, amostra, DADOS_EXEMPLO);
      else Paineis.mercado({estilo: v, ativos: v === "texto" ? ["dolar", "euro"] : ["dolar", "euro", "btc"]}, amostra, MERCADO_EXEMPLO);
      palco.append(amostra);
      if (v !== "letreiro") caberNaMiniatura(palco, amostra);
    }, () => aplicar("estilo", v)))));
}

// reduz a amostra até nada dela ficar cortado na miniatura
function caberNaMiniatura(palco, amostra) {
  const vigia = new ResizeObserver(() => {
    if (!palco.clientWidth) return;
    vigia.disconnect();
    const caixas = [amostra, ...amostra.querySelectorAll("*")].map(n => n.getBoundingClientRect()).filter(r => r.width);
    const medida = (de, ate) => Math.max(...caixas.map(r => r[ate])) - Math.min(...caixas.map(r => r[de]));
    const sobra = Math.min((palco.clientWidth - 12) / medida("left", "right"), (palco.clientHeight - 8) / medida("top", "bottom"));
    if (sobra < 1) amostra.style.zoom = .78 * sobra;
  });
  vigia.observe(palco);
}

// ---------- blocos de uma métrica só (ou de um ativo só) ----------
// cada bloco é um widget igual ao de origem, com um item: move, redimensiona e tem estilo próprio
const blocoDe = (e, chave, valor) => ({...copia(e), id: novoId(), [chave]: [valor], largura: 0, altura: 0});

// o primeiro ponto da grade, a partir do widget, onde não há outro
function lugarLivre(e) {
  const ocupado = (x, y) => S.telas[monitor].elementos.some(o => Math.abs(o.x - x) < 11 && Math.abs(o.y - y) < 9);
  for (let n = 1; n < 80; n++) {
    const x = 5 + (e.x - 5 + (n % 7) * 13) % 91, y = 5 + (e.y - 5 + Math.floor(n / 7) * 11) % 91;
    if (!ocupado(x, y)) return {x, y};
  }
  return {x: e.x, y: e.y};
}

function somarBlocos(novos, tirar) {
  const resta = S.telas[monitor].elementos.length - (tirar ? 1 : 0);
  if (resta + novos.length > 80) return avisar("Cabem até 80 widgets por monitor.");
  // em grade, a partir do canto do widget de origem, para não nascerem um em cima do outro
  const colunas = Math.ceil(Math.sqrt(novos.length)), linhas = Math.ceil(novos.length / colunas);
  const preso = (v, max) => Math.min(95 - max, Math.max(5, v));
  const x0 = preso(novos[0].x, (colunas - 1) * 13), y0 = preso(novos[0].y, (linhas - 1) * 11);
  novos.forEach((b, i) => Object.assign(b, {x: x0 + (i % colunas) * 13, y: y0 + Math.floor(i / colunas) * 11}));
  const origem = selecionado;
  selecionado = novos[0].id;
  mudarTela(t => {
    if (tirar) t.elementos = t.elementos.filter(x => x.id !== origem);
    t.elementos.push(...novos);
  });
  desenharPainel();
}

function secaoDeBlocos(e, chave, opcoes, atuais) {
  const solto = opcoes.map(([v, t]) => [v, t]);
  return secao("Blocos individuais",
    escolha("Novo bloco só com", [["", "Escolha…"], ...solto], "", v =>
      v && somarBlocos([{...blocoDe(e, chave, v), ...lugarLivre(e)}], false)),
    el("div", {classe: "botoes"}, botao("Separar um bloco para cada", () =>
      atuais.length > 1 ? somarBlocos(atuais.map(v => blocoDe(e, chave, v)), true) : avisar("Este bloco já tem um item só."))));
}

function secoesDoComputador(e, aplicar) {
  const itens = new Set(e.itens || ["cpu", "memoria", "gpu_temp"]);
  return [secao("Itens", el("div", {classe: "marcas"}, ...ITENS.map(([v, t]) => {
    const i = el("input", {type: "checkbox", checked: itens.has(v)});
    i.onchange = () => {
      i.checked ? itens.add(v) : itens.delete(v);
      aplicar("itens", ITENS.map(x => x[0]).filter(x => itens.has(x)));
    };
    return el("label", {}, i, t);
  }))), secaoDeBlocos(e, "itens", ITENS, ITENS.map(x => x[0]).filter(x => itens.has(x)))];
}

function secoesDoMercado(e, aplicar, redesenhar) {
  const ativos = e.ativos || [];
  const nome = c => (S.mercado_opcoes.find(o => o[0] === c) || [c, c.replace("acao:", "")])[1];
  const definir = lista => { aplicar("ativos", lista); redesenhar(); };
  const incluir = c => {
    if (ativos.includes(c)) return;
    if (ativos.length >= 30) return avisar("Cabem até 30 ativos.");
    definir([...ativos, c]);
  };
  const codigo = el("input", {type: "text", placeholder: "PETR4, ITUB4, AAPL…", maxLength: 14});
  const somar = () => {
    const c = codigo.value.trim().toUpperCase();
    if (/^[A-Z0-9.^=-]{1,14}$/.test(c)) incluir("acao:" + c);
    else avisar("Código inválido.");
  };
  codigo.onkeydown = ev => { if (ev.key === "Enter") somar(); };
  return [secao("Ativos",
    ...ativos.map(c => el("div", {classe: "ativo-linha"}, el("span", {textContent: nome(c)}),
      botao("✕", () => definir(ativos.filter(x => x !== c))))),
    escolha("Adicionar", [["", "Escolha…"], ...S.mercado_opcoes.filter(o => !ativos.includes(o[0]))], "", v => v && incluir(v)),
    el("div", {classe: "campo"}, codigo, botao("＋ Ação", somar)),
    marca("Verde e vermelho na variação", e.cores_variacao !== false, v => aplicar("cores_variacao", v)),
    el("p", {classe: "fraco", textContent: "Banco Central, AwesomeAPI e Yahoo Finance. Pode haver atraso; não é recomendação de investimento."})),
    secaoDeBlocos(e, "ativos", [...S.mercado_opcoes, ...ativos.filter(c => c.startsWith("acao:")).map(c => [c, nome(c)])], ativos)];
}

const DADOS_EXEMPLO = {cpu: 37, memoria: 62, usada: 19.8, total: 31.9, disco: 71, disco_livre: 412, desce: 1830000,
  sobe: 96000, ligado: 93000, bateria: null, gpu: {uso: 48, temperatura: 54, usada: 5.2, total: 16}};
const MERCADO_EXEMPLO = {dolar: {nome: "Dólar", valor: "R$ 5,72", variacao: .74}, euro: {nome: "Euro", valor: "R$ 6,02", variacao: -.1},
  btc: {nome: "Bitcoin", valor: "R$ 276 mil", variacao: 1.46}};
const HISTORIA_EXEMPLO = [18, 22, 30, 26, 41, 38, 52, 47, 33, 36, 58, 64, 49, 44, 51, 39, 45, 62, 57, 48];

// miniatura clicável, desenhada pelo mesmo código da área de trabalho
function ladrilho(nome, ativo, montar, aoClicar) {
  const palco = el("span", {classe: "ladrilho-palco"}), b = el("button", {classe: "ladrilho" + (ativo ? " ativo" : "")},
    palco, el("small", {textContent: nome}));
  montar(palco);
  b.onclick = () => {
    b.parentElement.querySelectorAll(".ativo").forEach(x => x.classList.remove("ativo"));
    b.classList.add("ativo");
    aoClicar();
  };
  return b;
}

function secaoDeAparencia(e, aplicar, redesenhar) {
  const atual = {...Molduras.de(e)};
  const guardar = m => {
    delete e.vidro;
    e.cartao = false;
    aplicar("moldura", {...m});
  };
  const muda = (chave, valor) => { atual[chave] = valor; guardar(atual); };
  const tipos = el("div", {classe: "ladrilhos"}, ...Molduras.TIPOS.map(([tipo, nome]) => ladrilho(nome, atual.tipo === tipo, palco => {
    const amostra = el("span", {classe: "amostra", textContent: "14:32"});
    Molduras.aplicar(amostra, {...Molduras.novo(tipo), raio: 16, folga: 30});
    palco.append(amostra);
  }, () => { lembrar(); guardar(Molduras.novo(tipo)); redesenhar(); })));
  const com = atual.tipo, ajuste = (rotulo, chave, max) => faixa(rotulo, atual[chave], 0, max, 1, v => muda(chave, v));
  const cor = (rotulo, chave) => seletorDeCor(rotulo, atual[chave], v => muda(chave, v));
  const opcional = (rotulo, chave) => {
    const linha = seletorDeCor(rotulo, e[chave] || e.cor, v => aplicar(chave, v));
    if (e[chave]) linha.append(el("button", {classe: "limpar", textContent: "✕", title: "Voltar à cor do texto",
      onclick: () => { lembrar(); delete e[chave]; aplicar("cor", e.cor); redesenhar(); }}));
    return linha;
  };
  const ajustes = com === "nenhum" ? [] : [
    ...(com === "linha" ? [] : [cor("Cor do fundo", "cor")]),
    ...(["gradiente", "neon", "linha"].includes(com) ? [cor("Segunda cor", "cor2")] : []),
    ajuste("Força do fundo", "forca", 100), ajuste(com === "linha" ? "Força da régua" : "Borda", "borda", 100),
    ...(["linha", "contorno"].includes(com) ? [] : [ajuste("Sombra", "sombra", 100)]),
    ...(["solido", "linha", "contorno"].includes(com) ? [] : [ajuste("Desfoque atrás", "desfoque", 40), ajuste("Efeito de lente", "refracao", 100)]),
    ...(com === "linha" ? [] : [ajuste("Cantos", "raio", 100)]), ajuste("Espaço interno", "folga", 100)];
  return secao("Aparência", tipos, ...ajustes,
    ...(["sistema", "mercado"].includes(e.tipo) ? [opcional("Cor de destaque", "destaque"), opcional("Cor dos rótulos", "cor_rotulo")] : []),
    faixa("Opacidade de tudo", e.opacidade, 0.05, 1, 0.05, v => aplicar("opacidade", v)),
    marca("Sombra no texto", e.sombra !== false, v => aplicar("sombra", v)));
}

function secaoDasLetras(e, aplicar) {
  const liga = (rotulo, chave) => marca(rotulo, e[chave], v => aplicar(chave, v));
  return secao("Letras",
    e.tipo === "relogio" ? "" : faixa("Proximidade das letras", e.espaco || 0, -0.2, 1.5, 0.01, v => aplicar("espaco", v)),
    faixa("Espaço entre palavras", e.palavras || 0, 0, 2, 0.05, v => aplicar("palavras", v)),
    faixa("Altura da linha", e.linha || 1.15, 0.7, 2.5, 0.05, v => aplicar("linha", v)),
    faixa("Grossura", e.peso || 400, 100, 900, 100, v => aplicar("peso", v)),
    liga("Itálico", "italico"), liga("Tudo maiúsculo", "maiusculas"),
    faixa("Contorno", e.contorno || 0, 0, 10, 0.5, v => aplicar("contorno", v)),
    seletorDeCor("Cor do contorno", e.contorno_cor || "#000000", v => aplicar("contorno_cor", v)),
    faixa("Brilho neon", e.brilho || 0, 0, 100, 1, v => aplicar("brilho", v)),
    seletorDeCor("Cor do brilho", e.brilho_cor || "#00a799", v => aplicar("brilho_cor", v)),
    faixa("Inclinar o widget", e.rotacao || 0, -180, 180, 1, v => aplicar("rotacao", v)));
}

const EFEITOS = {chuva: ["Chuva", "#b8d4ff"], neve: ["Neve", "#ffffff"], poeira: ["Poeira", "#e8d9ff"],
  vagalumes: ["Vaga-lumes", "#ffe27a"], neblina: ["Neblina", "#c9cfe0"], luz: ["Luz colorida", "#ff4f8e"], vinheta: ["Vinheta", "#000000"],
  brasas: ["Brasas", "#ff8a3d"], folhas: ["Folhas", "#d9822b"], fumaca: ["Fumaça", "#9aa0b4"], relampago: ["Relâmpago", "#dfe8ff"],
  raios: ["Raios de luz", "#ffe9b0"], granulado: ["Granulado", "#ffffff"], estrelas: ["Estrelas piscando", "#ffffff"],
  respingos: ["Respingos de chuva", "#cfe0ff"], bolhas: ["Bolhas", "#bfe9ff"], faiscas: ["Faíscas", "#ffc25c"]};

// nestes não há o que inclinar: o controle nem aparece
const SEM_INCLINACAO = ["luz", "vinheta", "granulado", "vagalumes", "neblina", "estrelas"];
// efeitos que mexem na própria imagem: os controles de cada um, além da força
const V = ["velocidade", "Velocidade", 0, 300], E = ["escala", "Tamanho", 10, 400], A = ["angulo", "Direção", -180, 180];
const R = ["raio", "Raio", 5, 150], X = ["ax", "Posição horizontal", 0, 100], Y = ["ay", "Posição vertical", 0, 100];
const NA_IMAGEM = {
  ondulacao: {nome: "Ondulação de água", cor: "#ffffff", controles: [V, E, A], usaCor: true},
  ondas: {nome: "Ondas", controles: [V, E, A]},
  causticas: {nome: "Reflexos de água", cor: "#9fdcff", controles: [V, E], usaCor: true},
  balanco: {nome: "Balanço ao vento", controles: [V, E]},
  tremor: {nome: "Tremor de câmera", controles: [V]},
  redemoinho: {nome: "Redemoinho", controles: [V, R, X, Y]},
  lente: {nome: "Lente", controles: [R, X, Y]},
  iluminacao: {nome: "Ponto de luz", cor: "#009eff", usaCor: true, semArea: true, forca: "Intensidade",
    padrao: {raio: 35, suave: 80, altura: 40, escuro: 0, forca: 60},
    controles: [["raio", "Alcance", 5, 150], ["suave", "Borda difusa", 0, 100], ["altura", "Altura da luz", 0, 100],
                ["escuro", "Escurecer em volta", 0, 100], X, Y]},
  resplendor: {nome: "Resplendor", cor: "#ffffff", controles: [E], usaCor: true},
  cintilar: {nome: "Cintilar", cor: "#ffffff", controles: [V, E], usaCor: true},
  brilho_passa: {nome: "Brilho que passa", cor: "#ffffff", controles: [V, E, A], usaCor: true},
  pulso: {nome: "Pulso de cor", cor: "#ffffff", controles: [V], usaCor: true},
  matiz: {nome: "Tingir", cor: "#00a799", controles: [], usaCor: true},
  desfoque: {nome: "Desfoque", controles: [E]},
  zoom_borrado: {nome: "Desfoque radial", controles: [X, Y]},
  cromatica: {nome: "Aberração cromática", controles: [A]},
  vhs: {nome: "Fita VHS", controles: [V]},
};
const novaNaImagem = (tipo, extra) => ({id: novoId(), tipo, ligado: true, frente: false, cor: NA_IMAGEM[tipo].cor || "#ffffff", forca: 50,
  velocidade: 100, escala: 100, angulo: 0, area: "tudo", ax: 50, ay: 50, raio: 40, suave: 30, ...NA_IMAGEM[tipo].padrao, ...extra});
const novaPorCima = (tipo, extra) => ({id: novoId(), tipo, ligado: true, frente: tipo === "chuva", cor: EFEITOS[tipo][1], opacidade: 60,
  quantidade: 50, velocidade: 100, tamanho: 100, angulo: 10, ...extra});
// cada luz nova nasce num lugar e numa cor diferentes: em cima da outra pareceria uma só
const LUGARES = [[50, 50], [25, 30], [75, 70], [75, 30], [25, 70], [50, 18], [50, 82], [12, 50]];
const CORES_DE_LUZ = ["#009eff", "#ff4f8e", "#ffb020", "#35d07f", "#a66bff", "#ffffff", "#ff5b35", "#39efe4"];
function novaLuz(existentes, extra) {
  const livre = LUGARES.findIndex(([x, y]) => !existentes.some(l => Math.hypot(l.ax - x, l.ay - y) < 8));
  const n = livre < 0 ? existentes.length % LUGARES.length : livre;
  return novaNaImagem("iluminacao", {ax: LUGARES[n][0], ay: LUGARES[n][1], cor: CORES_DE_LUZ[existentes.length % CORES_DE_LUZ.length], ...extra});
}
// a cópia de uma camada sai um pouco para o lado, para dar para pegar
const copiaDaCamada = c => ({...c, id: novoId(), ax: Math.min(100, (c.ax ?? 50) + 10), ay: Math.min(100, (c.ay ?? 50) + 10)});
const nomeDoEfeito = tipo => NA_IMAGEM[tipo] ? NA_IMAGEM[tipo].nome : EFEITOS[tipo][0];

// combinação pronta: areia escura molhada sob chuva, com uma luz de cor diferente em cada monitor
async function montarAreiaComChuva() {
  const cor = ["#009eff", "#ff4f8e"][S.monitores.findIndex(m => m.id === monitor) % 2] || "#009eff";
  if ((S.telas[monitor].efeitos || []).length &&
      !await perguntar("Montar a combinação?", "O fundo e as camadas de efeito deste monitor serão trocados. Desfazer volta.", "Montar")) return;
  mudarTela(t => {
    t.fundo = "inc_molhada";
    t.efeitos = [novaNaImagem("ondulacao", {forca: 45, velocidade: 50, escala: 100}), novaNaImagem("iluminacao", {cor, forca: 60, raio: 45, suave: 95, altura: 45, escuro: 25, ay: 45}),
      novaNaImagem("desfoque", {forca: 45, area: "topo", ay: 30, suave: 40}),
      novaPorCima("estrelas", {opacidade: 55, quantidade: 30, velocidade: 60, tamanho: 80}),
      novaPorCima("respingos", {opacidade: 60, quantidade: 45, tamanho: 130}),
      novaPorCima("chuva", {opacidade: 30, quantidade: 30, angulo: 6})];
  });
}
// os ajustes de cada camada abrem e fecham sozinhos, sem mexer nas outras
function gaveta(chave, ...partes) {
  const d = el("details", {open: abertas.has(chave)}, el("summary", {textContent: "Ajustar"}), ...partes);
  d.ontoggle = () => d.open ? abertas.add(chave) : abertas.delete(chave);
  return d;
}
function blocosDeEfeito(lista, mudar) {
  return lista.map((c, n) => {
    const ajuste = (rotulo, chave, min, max) => faixa(rotulo, c[chave] ?? NA_IMAGEM[c.tipo]?.padrao?.[chave], min, max, 1, v => mudar(l => l[n][chave] = v, false));
    const liga = el("input", {type: "checkbox", checked: c.ligado});
    liga.onchange = () => mudar(l => l[n].ligado = liga.checked);
    const mover = d => mudar(l => l.splice(n + d, 0, ...l.splice(n, 1)));
    const bloco = el("div", {classe: "parte"}, el("div", {classe: "parte-topo"}, liga, el("b", {textContent: nomeNaLista(lista, c)}),
      el("button", {textContent: "↑", disabled: !n, onclick: () => mover(-1)}),
      el("button", {textContent: "↓", disabled: n === lista.length - 1, onclick: () => mover(1)}),
      el("button", {textContent: "⧉", title: tr("Duplicar"), disabled: lista.length >= 20, onclick: () => mudar(l => l.splice(n + 1, 0, copiaDaCamada(l[n])))}),
      el("button", {textContent: "✕", onclick: () => mudar(l => l.splice(n, 1))})));
    const d = NA_IMAGEM[c.tipo];
    if (c.ligado && d) bloco.append(gaveta(c.id,
      ajuste(d.forca || "Força", "forca", 0, 100), d.usaCor ? seletorDeCor("Cor", c.cor, v => mudar(l => l[n].cor = v, false)) : null,
      ...d.controles.map(([chave, rotulo, min, max]) => ajuste(rotulo, chave, min, max)),
      ...(d.semArea ? [] : [
        escolha("Onde", [["tudo", "Imagem toda"], ["base", "Parte de baixo"], ["topo", "Parte de cima"], ["circulo", "Um círculo"]], c.area,
          v => mudar(l => l[n].area = v)),
        c.area === "base" || c.area === "topo" ? ajuste("Começa em", "ay", 0, 100) : null,
        ...(c.area === "circulo" ? [R, X, Y].filter(x => !d.controles.includes(x)).map(([k, t, min, max]) => ajuste(t, k, min, max)) : []),
        c.area !== "tudo" ? ajuste("Borda suave", "suave", 0, 100) : null])));
    else if (c.ligado) bloco.append(gaveta(c.id,
      marca("Na frente dos widgets", c.frente, v => mudar(l => l[n].frente = v)),
      seletorDeCor("Cor", c.cor, v => mudar(l => l[n].cor = v, false)),
      ajuste("Opacidade", "opacidade", 0, 100), ajuste("Quantidade", "quantidade", 1, 100),
      ajuste("Velocidade", "velocidade", 10, 300), ajuste("Tamanho", "tamanho", 20, 300),
      SEM_INCLINACAO.includes(c.tipo) ? null : ajuste("Inclinação", "angulo", -45, 45)));
    return bloco;
  });
}
// com mais de uma camada do mesmo tipo, elas são numeradas
function nomeNaLista(lista, c) {
  const iguais = lista.filter(x => x.tipo === c.tipo);
  return tr(nomeDoEfeito(c.tipo)) + (iguais.length > 1 ? " " + (iguais.indexOf(c) + 1) : "");
}
const mexeNaImagem = i => ["imagem", "video", "animado"].includes(i?.tipo) && !/\.gif($|\?)/i.test(i.url || "");
function escolherEfeito(lista, mudar, aoEntrar = () => {}) {
  return [["Mexer na imagem", Object.entries(NA_IMAGEM).map(([v, d]) => [v, d.nome]), novaNaImagem],
    ["Por cima", Object.entries(EFEITOS).map(([v, [n]]) => [v, n]), novaPorCima]].map(([rotulo, opcoes, nova]) =>
    escolha(rotulo, [["", "Escolha…"], ...opcoes], "", v => {
      if (!v) return;
      if (lista.length >= 20) return avisar("Cabem até 20 camadas.");
      const camada = v === "iluminacao" ? novaLuz(lista.filter(c => c.tipo === v)) : nova(v);
      aoEntrar(camada);
      lista.forEach(c => abertas.delete(c.id));  // só a nova fica aberta
      abertas.add(camada.id);
      mudar(l => l.push(camada));
    }));
}
const SEM_IMAGEM = "Para mexer na imagem, escolha um fundo da biblioteca: no papel de parede do Windows, em GIFs e em fundos de página estes efeitos não aparecem.";
function secaoDeEfeitos(t) {
  const lista = t.efeitos || [];
  const mudar = (funcao, redesenhar = true) => mudarTela(tela => { tela.efeitos = tela.efeitos || []; funcao(tela.efeitos); }, redesenhar);
  return [el("h3", {textContent: "Camadas de efeito"}), ...blocosDeEfeito(lista, mudar),
    lista.some(c => NA_IMAGEM[c.tipo]) && !mexeNaImagem(item(t.fundo)) ? texto(SEM_IMAGEM) : null,
    ...escolherEfeito(lista, mudar),
    el("div", {classe: "botoes"}, botao("Montar: areia escura com chuva", montarAreiaComChuva))];
}

// largura e altura da caixa, em % do monitor, sem mudar o tamanho das letras (0 = automático)
function secaoDaCaixa(e, aplicar, redesenhar) {
  const medir = (chave, outro) => v => {
    const antes = e[chave];
    aplicar(chave, v);
    if (e.travado && antes && v && e[outro]) {
      aplicar(outro, Math.min(100, Math.max(2, Math.round(e[outro] * v / antes * 10) / 10)));
      redesenhar();
    }
  };
  return secao("Largura e altura",
    faixa("Largura %", e.largura || 0, 0, 100, 0.5, medir("largura", "altura")),
    faixa("Altura %", e.altura || 0, 0, 100, 0.5, medir("altura", "largura")),
    marca("Travar proporção", e.travado, v => aplicar("travado", v)),
    el("div", {classe: "botoes"},
      botao("Largura da tela", () => { aplicar("largura", 100); aplicar("x", 50); redesenhar(); }),
      botao("Automático", () => { aplicar("largura", 0); aplicar("altura", 0); redesenhar(); })),
    el("p", {classe: "fraco", textContent: "0 é automático. Na prévia, os quadrados do lado e de baixo esticam a caixa; o círculo aumenta tudo."}));
}

function propriedades(e, aplicar, remover, redesenhar) {
  const partes = [el("h3", {textContent: NOMES[e.tipo]})];
  if (e.tipo === "texto") {
    const t = el("textarea", {value: e.texto || "", placeholder: "Seu texto"});
    t.oninput = () => aplicar("texto", t.value);
    partes.push(t);
  }
  partes.push(faixa("Tamanho", e.tamanho, 0.8, e.tipo === "imagem" ? 90 : 30, 0.1, v => aplicar("tamanho", v)));
  if (e.tipo !== "midia") partes.push(secaoDaCaixa(e, aplicar, redesenhar));
  if (e.tipo === "sistema" || e.tipo === "mercado") partes.push(secaoDeDesenho(e, aplicar));
  if (e.tipo === "relogio") partes.push(...secoesDoRelogio(e, aplicar, redesenhar));
  if (e.tipo === "sistema") partes.push(...secoesDoComputador(e, aplicar));
  if (e.tipo === "mercado") partes.push(...secoesDoMercado(e, aplicar, redesenhar));
  partes.push(secaoDeAparencia(e, aplicar, redesenhar));
  if (e.tipo !== "imagem") {
    // um seletor por texto do widget; a "fonte de tudo" volta todos a ela
    let porTexto = [];
    if (e.tipo === "relogio")
      porTexto = partesDe(e).filter(p => p.ligado !== false).map(p => seletorDeFonte(p.fonte, v =>
        aplicar("partes", copia(partesDe(e)).map(q => q.tipo === p.tipo ? {...q, fonte: v} : q)), PARTE[p.tipo], true));
    else
      porTexto = (TEXTOS_DO_WIDGET[e.tipo] || []).map(([chave, rotulo]) => seletorDeFonte((e.fontes || {})[chave],
        v => aplicar("fontes", {...e.fontes, [chave]: v}), rotulo, true));
    partes.push(secao("Fonte e cor", seletorDeFonte(e.fonte, v => {
      aplicar("fonte", v);
      if (e.tipo === "relogio") aplicar("partes", copia(partesDe(e)).map(p => ({...p, fonte: ""})));
      else if (porTexto.length) aplicar("fontes", {});
      redesenhar();
    }, porTexto.length ? "Fonte de tudo" : "Fonte"), ...porTexto, seletorDeCor("Cor", e.cor, v => aplicar("cor", v)),
      el("div", {classe: "botoes"}, botao("Importar fonte", async () => {
        const r = await chamar("importar_fonte");
        S = r.estado;
        desenharTudo();
      }))), secaoDasLetras(e, aplicar));
  }
  if (e.tipo === "clima") partes.push(marca("Mostrar umidade", e.umidade !== false, v => aplicar("umidade", v)), blocoCidade());
  partes.push(el("div", {classe: "botoes"}, botao("Centralizar", () => { aplicar("x", 50); }),
    botao("Remover", remover, "perigo")));
  return partes;
}

function blocoCidade() {
  const nome = el("input", {type: "text", placeholder: "Nome da cidade"});
  const lista = el("div", {classe: "lista"});
  const procurar = async () => {
    if (!nome.value.trim()) return;
    lista.replaceChildren(el("p", {classe: "fraco", textContent: "procurando…"}));
    const achadas = await chamar("cidades", nome.value).catch(() => []);
    lista.replaceChildren(...(achadas.length ? achadas.map(c => botao(c.nome, async () => {
      S = await chamar("definir_cidade", c);
      desenharTudo();
    })) : [el("p", {classe: "fraco", textContent: "Nenhuma cidade encontrada."})]));
  };
  nome.onkeydown = ev => { if (ev.key === "Enter") procurar(); };
  return el("div", {}, el("h3", {textContent: "Cidade"}),
    el("p", {classe: "fraco", textContent: S.cidade ? S.cidade.nome : "Nenhuma escolhida"}),
    el("div", {classe: "campo"}, nome, botao("Buscar", procurar)), lista);
}

function desenharPainel() {
  const painel = $("painel"), t = S.telas[monitor];
  if (selecionado === "midia") {
    painel.replaceChildren(el("h3", {textContent: "Controle de mídia"}),
      el("p", {classe: "fraco", textContent: "Um cartão com capa e botões de anterior, tocar e próxima. Arraste na prévia ou no próprio desktop."}),
      marca("Travar no desktop", S.travar_widgets, async v => { S = await chamar("opcao", "travar_widgets", v); }),
      el("div", {classe: "botoes"}, botao("Remover", async () => {
        S = await chamar("ligar_midia", false);
        selecionado = null;
        desenharTudo();
      }, "perigo")));
    return;
  }
  const e = t.elementos.find(x => x.id === selecionado);
  if (e) {
    let ultima = null;
    const rolagem = painel.scrollTop;
    painel.replaceChildren(...propriedades(e, (chave, valor) => {
      if (ultima !== chave) { lembrar(); ultima = chave; }  // um desfazer por controle, não por pixel
      e[chave] = valor;
      atualizarPrevias();
      guardar();
    }, () => { selecionado = null; mudarTela(tela => tela.elementos = tela.elementos.filter(x => x.id !== e.id)); },
      desenharPainel));
    if (S.monitores.length > 1) painel.append(escolha("Monitor",
      S.monitores.map((m, n) => [m.id, `Monitor ${n + 1}`]), monitor, async destino => {
        lembrar();
        t.elementos = t.elementos.filter(x => x.id !== e.id);
        S.telas[destino].elementos.push(e);
        await guardar(monitor, 0);
        monitor = destino;
        await guardar(destino, 0);
        desenharPainel();
        atualizarPrevias();
      }));
    painel.scrollTop = rolagem;
    return;
  }
  const n = S.monitores.findIndex(m => m.id === monitor);
  const partes = [el("h3", {textContent: "Monitor " + (n + 1)}),
    el("p", {classe: "fraco", textContent: "Adicione widgets pela lateral esquerda. O fundo e os widgets deste monitor são desenhados pelo WinHub."}),
    el("h3", {textContent: "Fundo"}),
    escolha("Arquivo", [["", "Papel de parede do Windows"], ...S.biblioteca.map(i => [i.id, nomeDe(i)])], t.fundo || "",
      v => mudarTela(tela => Object.assign(tela, {fundo: v || null, zoom: 1, px: 50, py: 50}))),
    escolha("Encaixe", [["cover", "Preencher"], ["contain", "Ajustar (inteiro)"], ["fill", "Esticar"]], t.encaixe,
      v => mudarTela(tela => tela.encaixe = v)),
    faixa("Zoom", t.zoom, 1, 4, 0.05, v => mudarTela(tela => tela.zoom = v, false)),
    el("div", {classe: "botoes"}, botao("Recentralizar", () => mudarTela(tela => Object.assign(tela, {zoom: 1, px: 50, py: 50}))),
      botao("Editar", () => {
        if (!t.fundo) return avisar("Escolha um arquivo primeiro.");
        if (item(t.fundo)?.incluido) return avisar("Na Biblioteca, use “Copiar para editar”.");
        editando = t.fundo;
        abrirAba("editor");
      }),
      S.monitores.length > 1 ? botao("Copiar fundo p/ todos", async () => {
        lembrar();
        for (const m of S.monitores) {
          Object.assign(S.telas[m.id], {fundo: t.fundo, encaixe: t.encaixe});
          await guardar(m.id, 0);
        }
        atualizarPrevias();
      }, "inteiro") : null,
      botao("Usar na tela de bloqueio", async () => {
        if (!await perguntar("Usar na tela de bloqueio?", "A imagem da tela de bloqueio e de senha do Windows passa a ser este fundo, parado e sem os widgets. Para voltar ao que era, use Personalização → Tela de bloqueio no Windows.", "Usar")) return;
        avisar("Aplicando…");
        avisar(await chamar("tela_de_bloqueio", monitor));
      }, "inteiro")), ...secaoDeEfeitos(t)];
  if (item(t.fundo)?.tipo === "aovivo")
    partes.push(texto("Sem fundo próprio, o vidro dos widgets não enxerga o que está por baixo: use cor e brilho."));
  if (t.elementos.length) partes.push(el("h3", {textContent: "Neste monitor"}), el("div", {classe: "lista"},
    ...t.elementos.map(x => botao(NOMES[x.tipo] + (x.texto ? ": " + x.texto.slice(0, 20) : ""),
      () => { selecionado = x.id; desenharPainel(); atualizarPrevias(); }))));
  painel.replaceChildren(...partes.filter(Boolean));
}

function tecla(k, shift, ctrl) {
  if (ctrl && k.toLowerCase() === "z") return desfazer();
  if (!selecionado || selecionado === "midia") return;
  const passo = shift ? 2 : 0.25, d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[k];
  if (d) mudarTela(t => {
    const e = t.elementos.find(x => x.id === selecionado);
    e.x = Math.min(100, Math.max(0, e.x + d[0] * passo));
    e.y = Math.min(100, Math.max(0, e.y + d[1] * passo));
  }, false);
  else if (k === "Delete") mudarTela(t => { t.elementos = t.elementos.filter(x => x.id !== selecionado); selecionado = null; });
}

async function mensagem(ev) {
  const d = ev.data || {};
  if (d.tipo === "busca-pronta" && quadroBusca) { quadroBusca.pronto = true; return enviarBusca(); }
  if (d.tipo === "arrastando") return marcarArraste();
  if (edQuadro && ev.source === edQuadro.iframe.contentWindow) return mensagemEditor(d);
  const achado = [...quadros].find(([, q]) => q.iframe.contentWindow === ev.source);
  if (!achado) return;
  const [id, q] = achado;
  if (d.tipo === "pronto") { q.pronto = true; return atualizarPrevias(); }
  if (d.tipo === "tecla") return tecla(d.tecla, d.shift, d.ctrl);
  monitor = id;
  const t = S.telas[id];
  if (d.tipo === "selecionar") {
    selecionado = d.id;
    desenharPainel();
    return atualizarPrevias();
  }
  if (d.tipo === "mover" && d.id === "midia") {
    S = await chamar("posicionar_midia", id, d.x, d.y);
    return atualizarPrevias();
  }
  if (d.tipo === "luz") {
    const luz = (t.efeitos || []).find(x => x.id === d.id);
    if (!luz) {  // é uma luz do próprio fundo: a posição é guardada nele
      const i = item(t.fundo), minha = i && efeitosDoItem(i).find(x => x.id === d.id);
      if (!minha) return;
      Object.assign(minha, {ax: d.ax, ay: d.ay});
      await chamar("salvar_item", i.id, i.nome, i.ajustes, i.camadas);
      return atualizarPrevias();
    }
    lembrar();
    Object.assign(luz, {ax: d.ax, ay: d.ay});
    guardar(id);
    desenharPainel();
    return atualizarPrevias();
  }
  lembrar();
  if (d.tipo === "mover") Object.assign(t.elementos.find(x => x.id === d.id), {x: d.x, y: d.y, tamanho: d.tamanho,
                                                                             largura: d.largura, altura: d.altura});
  if (d.tipo === "enquadrar") Object.assign(t, {px: d.px, py: d.py});
  if (d.tipo === "zoom") t.zoom = d.zoom;
  guardar(id);
  desenharPainel();
}

// ---------- Biblioteca ----------

function miniaturaAnimada(tema, opcoes, id) {
  const c = el("canvas", {classe: "miniatura", width: 432, height: 243});
  if (id) c.dataset.item = id;
  Animados.desenhar(tema, c, opcoes);
  return c;
}
function miniatura(tipo, url, i) {
  if (tipo === "animado") return miniaturaAnimada(url, i?.ajustes?.opcoes, i?.id);
  if (tipo === "aovivo") return el("div", {classe: "miniatura", textContent: "▣"});
  if (!url) return el("div", {classe: "miniatura", textContent: tipo === "web" ? "🌐" : "⚠"});
  if (tipo === "video") {
    const v = el("video", {classe: "miniatura", src: url + "#t=0.5", muted: true, preload: "metadata", loop: true});
    v.onmouseenter = () => v.play().catch(() => {});
    v.onmouseleave = () => v.pause();
    v.onerror = () => v.replaceWith(el("div", {classe: "miniatura", textContent: "formato não suportado"}));
    return v;
  }
  return el("img", {classe: "miniatura", src: url, loading: "lazy"});
}

async function usar(id, destino) {
  lembrar();
  for (const m of destino ? [destino] : S.monitores.map(m => m.id)) {
    Object.assign(S.telas[m], {fundo: id, zoom: 1, px: 50, py: 50});
    await guardar(m, 0);
  }
  atualizarPrevias();
  desenharPainel();
  avisar("Aplicado.");
}

const TIPOS_DA_BIBLIOTECA = [["", "Todos"], ["video", "Vídeos"], ["imagem", "Imagens e GIFs"], ["web", "Páginas web"], ["animado", "Animados"]];
const DESCRICAO = {video: "vídeo", imagem: "imagem", web: "página web", animado: "animado · vem com o WinHub", aovivo: "o que já está na área de trabalho continua aparecendo"};
let filtroBib = "", filtroGrupo = "", escolhido = null;
abertas.add("Bibliotecas");
// nomes dados pela pessoa levam uma marca para não serem traduzidos
const proprio = nome => nome + "\u200b";
async function mudarBibliotecas(...pedido) {
  S = await chamar(...pedido);
  desenharCatalogo();
  desenharBiblioteca();
}
function secaoDeBibliotecas(linha) {
  if (!S.grupos.includes(filtroGrupo)) filtroGrupo = "";
  const nova = el("input", {type: "text", placeholder: "Nova biblioteca", maxLength: 40});
  nova.onkeydown = async e => {
    if (e.key !== "Enter" || !nova.value.trim()) return;
    filtroGrupo = nova.value.trim();
    await mudarBibliotecas("grupo_criar", filtroGrupo);
  };
  const partes = [linha("•", "Todas", () => { filtroGrupo = ""; desenharCatalogo(); desenharBiblioteca(); }, filtroGrupo ? "" : "ativa"),
    ...S.grupos.map(g => linha("▸", proprio(g), () => { filtroGrupo = g; desenharCatalogo(); desenharBiblioteca(); }, filtroGrupo === g ? "ativa" : "")),
    nova];
  if (filtroGrupo) {
    const nome = el("input", {type: "text", value: filtroGrupo, maxLength: 40, title: tr("Renomear")});
    nome.onchange = async () => {
      const antigo = filtroGrupo, novo = nome.value.trim();
      if (!novo || novo === antigo) return;
      filtroGrupo = novo;
      await mudarBibliotecas("grupo_mudar", antigo, novo);
    };
    partes.push(campo("Renomear", nome), botao("Desfazer biblioteca", () => mudarBibliotecas("grupo_mudar", filtroGrupo, ""), "perigo"));
  }
  return partes;
}
function desenharCatalogo() {
  const aba = document.querySelector(".aba.ativa").id, alvo = $("catalogo");
  const lista = (titulo, botoes) => secao(titulo, el("div", {classe: "catalogo-lista"}, ...botoes));
  const linha = (icone, nome, acao, classe = "") => el("button", {classe, onclick: acao}, el("i", {textContent: icone}), nome);
  if (aba === "telas") alvo.replaceChildren(lista("Widgets", ["relogio", "clima", "sistema", "mercado", "midia", "texto", "imagem"]
    .map(tipo => linha(ICONES[tipo], NOMES[tipo], () => adicionar(tipo)))));
  else if (aba === "biblioteca") alvo.replaceChildren(lista("Tipo", TIPOS_DA_BIBLIOTECA.filter(([t]) => t !== "web" || S.biblioteca.some(i => i.tipo === "web")).map(([v, t]) =>
    linha("•", t, () => { filtroBib = v; desenharCatalogo(); desenharBiblioteca(); }, filtroBib === v ? "ativa" : ""))), lista("Bibliotecas", secaoDeBibliotecas(linha)));
  else alvo.replaceChildren();
}
function desenharBiblioteca() {
  const q = $("busca").value.trim().toLowerCase();
  const lista = S.biblioteca.filter(i => (!filtroBib || i.tipo === filtroBib) && (!filtroGrupo || i.grupo === filtroGrupo) && i.nome.toLowerCase().includes(q));
  $("itens").replaceChildren(...(lista.length ? lista.map(i => el("div", {classe: "item" + (i.id === escolhido ? " sel" : ""),
    onclick: () => { escolhido = i.id; desenharBiblioteca(); }},
    miniatura(i.tipo, i.tipo === "web" ? "" : i.url, i),
    el("div", {classe: "corpo"}, el("b", {textContent: nomeDe(i), title: nomeDe(i)}),
      el("span", {classe: "fraco", textContent: !i.existe ? "arquivo não encontrado" : DESCRICAO[i.tipo]})))) : [el("p", {classe: "fraco", textContent: "Nada encontrado."})]));
  painelBiblioteca();
}
function painelBiblioteca() {
  const i = item(escolhido);
  if (!i) return $("bib_painel").replaceChildren(el("h3", {textContent: "Nenhum item"}), texto("Clique num item para usar, editar ou excluir."));
  $("bib_painel").replaceChildren(...[miniatura(i.tipo, i.tipo === "web" ? "" : i.url, i), el("h3", {textContent: nomeDe(i)}), texto(DESCRICAO[i.tipo]),
    el("h3", {textContent: "Usar em"}),
    el("div", {classe: "botoes"}, ...S.monitores.map((m, n) => botao("Tela " + (n + 1), () => usar(i.id, m.id))),
      S.monitores.length > 1 ? botao("Todas", () => usar(i.id)) : null),
    i.incluido ? null : (() => {
      const nome = el("input", {type: "text", value: i.nome, maxLength: 80});
      nome.onchange = () => nome.value.trim() && mudarBibliotecas("renomear", i.id, nome.value);
      return campo("Nome", nome);
    })(),
    S.grupos.length ? escolha("Biblioteca", [["", "Nenhuma"], ...S.grupos.map(g => [g, proprio(g)])], i.grupo, v => mudarBibliotecas("item_grupo", i.id, v))
      : texto("Para agrupar, crie uma biblioteca na lateral."),
    i.tipo === "aovivo" ? null : el("div", {classe: "botoes"}, ...(i.incluido ? [botao("Copiar para editar", async () => {
        const r = await chamar("duplicar", i.id);
        S = r.estado;
        editando = r.id;
        desenharTudo();
        abrirAba("editor");
      })] : [botao("Editar", () => { editando = i.id; abrirAba("editor"); }),
      botao("Duplicar", async () => {
        const r = await chamar("duplicar", i.id);
        S = r.estado;
        escolhido = r.id;
        desenharTudo();
      }),
      botao("Excluir", async () => {
        if (!await perguntar("Excluir da biblioteca?", `"${i.nome}" será apagado.`, "Excluir", true)) return;
        S = await chamar("excluir", i.id);
        desenharTudo();
      }, "perigo")])), ...opcoesDoFundo(i, painelBiblioteca)].filter(Boolean));
}
let opcoesEspera = null;
function opcoesDoFundo(i, redesenhar) {
  if (i.tipo !== "animado") return [];
  const valores = Animados.completas(i.url, i.ajustes.opcoes);
  const aplicar = () => {
    document.querySelectorAll(`canvas[data-item="${i.id}"]`).forEach(c => Animados.desenhar(i.url, c, i.ajustes.opcoes));
    atualizarPrevias();
    if ($("editor").classList.contains("ativa")) previaEditor();
    clearTimeout(opcoesEspera);
    opcoesEspera = setTimeout(() => chamar("definir_opcoes", i.id, i.ajustes.opcoes || {}), 300);
  };
  const muda = (chave, v) => { i.ajustes.opcoes = {...i.ajustes.opcoes, [chave]: v}; aplicar(); };
  return [el("h3", {textContent: "Opções do papel"}), ...Animados.opcoes(i.url).map(o => {
    const v = valores[o.chave], mudar = x => muda(o.chave, x);
    if (o.tipo === "color") return seletorDeCor(o.nome, v, mudar);
    if (o.tipo === "bool") return marca(o.nome, v, mudar);
    if (o.tipo === "combo") return escolha(o.nome, o.opcoes, v, mudar);
    return faixa(o.nome, v, o.min, o.max, 1, mudar);
  }), el("div", {classe: "botoes"}, botao("Voltar ao original", () => { i.ajustes.opcoes = {}; aplicar(); redesenhar(); }))];
}

async function importados(novos, recusados) {
  filtroGrupo = "";  // o que acabou de entrar não está em nenhuma biblioteca
  S = await chamar("estado");
  desenharTudo();
  if (novos || recusados) avisar(`${novos} importado(s)` + (recusados ? `, ${recusados} em formato não aceito` : ""));
}

// ---------- Editor ----------

function cenaEditor() {
  const i = item(editando);
  return {encaixe: "cover", zoom: 1, px: 50, py: 50, fundo: fundoDe(i) && {...fundoDe(i), camadas: i.camadas}, elementos: [], editarCamadas: true};
}
function guardarItem() {
  clearTimeout(edTemporizador);
  const i = item(editando);
  edTemporizador = setTimeout(() => chamar("salvar_item", i.id, i.nome, i.ajustes, i.camadas)
    .then(() => atualizarPrevias()), 300);
}
function previaEditor() { if (edQuadro) enviar(edQuadro, cenaEditor(), edMarcado); }

function desenharEditor() {
  const meus = S.biblioteca.filter(i => !i.incluido);
  if (!meus.some(i => i.id === editando)) editando = meus[0]?.id || null;
  $("ed_item").replaceChildren(...meus.map(i => new Option(nomeDe(i), i.id)));
  $("ed_item").value = editando || "";
  const i = item(editando);
  $("ed_vazio").hidden = !!i;
  $("ed_moldura").hidden = !i;
  $("ed_copia").disabled = !i;
  if (!i) return $("ed_painel").replaceChildren();
  if (!edQuadro) {
    const iframe = el("iframe", {src: S.cena_url});
    $("ed_moldura").append(iframe);
    edQuadro = {iframe, pronto: false};
  }
  const m = S.monitores.find(x => x.id === monitor) || S.monitores[0];
  const palco = $("ed_moldura").parentElement;
  const k = Math.min((palco.clientWidth - 60) / m.largura, (palco.clientHeight - 60) / m.altura);
  if (k > 0) {
    Object.assign($("ed_moldura").style, {width: m.largura * k + 10 + "px", height: m.altura * k + 10 + "px"});
    edQuadro.inverso = ajustarQuadro(edQuadro.iframe, m, m.largura * k);
  }
  painelEditor();
  previaEditor();
}

// efeitos do próprio fundo, feitos no Editor ("luzes" é o nome usado na versão anterior)
const efeitosDoItem = i => i.ajustes.efeitos || i.ajustes.luzes || [];
function efeitosDoEditor(i) {
  const a = i.ajustes, lista = efeitosDoItem(i);
  const mudar = (funcao, redesenhar = true) => {
    const nova = [...efeitosDoItem(i)];
    funcao(nova);
    a.efeitos = nova;
    delete a.luzes;
    previaEditor();
    guardarItem();
    if (redesenhar) painelEditor();
  };
  // quem tingia a tela inteira ganha a mesma cor na primeira luz localizada
  const herdarCor = c => { if (c.tipo === "iluminacao" && a.tomForca) { c.cor = a.tom; a.tomForca = 0; } };
  return [el("h3", {textContent: "Efeitos"}), ...blocosDeEfeito(lista, mudar),
    lista.some(c => c.tipo === "iluminacao") ? texto("Arraste o círculo na prévia para mudar a luz de lugar.") : null,
    mexeNaImagem(i) ? null : texto(SEM_IMAGEM),
    ...escolherEfeito(lista, mudar, herdarCor),
    el("div", {classe: "botoes"}, botao("＋ Ponto de luz", () => {
      if (lista.length >= 20) return avisar("Cabem até 20 camadas.");
      const luz = novaLuz(lista.filter(c => c.tipo === "iluminacao"));
      herdarCor(luz);
      lista.forEach(c => abertas.delete(c.id));
      abertas.add(luz.id);
      mudar(l => l.push(luz));
    }))].filter(Boolean);
}
function painelEditor() {
  const i = item(editando), a = i.ajustes, camada = i.camadas.find(c => c.id === edMarcado);
  const ajuste = (chave, valor) => { a[chave] = valor; previaEditor(); guardarItem(); };
  if (camada) {
    return $("ed_painel").replaceChildren(botao("← Voltar aos filtros", () => { edMarcado = null; painelEditor(); previaEditor(); }),
      ...propriedades(camada, (k, v) => { camada[k] = v; previaEditor(); guardarItem(); },
        () => { i.camadas = i.camadas.filter(c => c !== camada); edMarcado = null; painelEditor(); previaEditor(); guardarItem(); },
        painelEditor));
  }
  const tom = el("input", {type: "color", value: a.tom || "#1a2a6c"});
  aoMexer(tom, () => { if (!a.tomForca) a.tomForca = 25; ajuste("tom", tom.value); });
  const nome = el("input", {type: "text", value: i.nome});
  nome.onchange = () => { i.nome = nome.value; guardarItem(); };
  const novaCamada = async tipo => {
    let extra = {};
    if (tipo === "imagem") {
      const r = await chamar("escolher_imagem");
      if (!r) return;
      extra = {arquivo: r.arquivo, url: r.url};
    }
    const c = novoElemento(tipo, extra);
    i.camadas.push(c);
    edMarcado = c.id;
    painelEditor();
    previaEditor();
    guardarItem();
  };
  $("ed_painel").replaceChildren(...[el("h3", {textContent: "Item"}), campo("Nome", nome),
    ...opcoesDoFundo(i, painelEditor),
    el("h3", {textContent: "Filtros"}),
    faixa("Brilho", a.brilho ?? 100, 20, 180, 1, v => ajuste("brilho", v)),
    faixa("Contraste", a.contraste ?? 100, 50, 150, 1, v => ajuste("contraste", v)),
    faixa("Saturação", a.saturacao ?? 100, 0, 200, 1, v => ajuste("saturacao", v)),
    faixa("Desfoque", a.desfoque ?? 0, 0, 40, 1, v => ajuste("desfoque", v)),
    ...efeitosDoEditor(i),
    el("h3", {textContent: "Tingir a tela toda"}),
    campo("Cor por cima", tom),
    faixa("Força da cor", a.tomForca ?? 0, 0, 80, 1, v => ajuste("tomForca", v)),
    i.tipo === "video" ? faixa("Velocidade", a.velocidade ?? 100, 25, 200, 5, v => ajuste("velocidade", v)) : null,
    el("div", {classe: "botoes"}, botao("Zerar filtros", () => { i.ajustes = Object.fromEntries(["opcoes", "efeitos", "luzes"].filter(k => i.ajustes[k]).map(k => [k, i.ajustes[k]])); painelEditor(); previaEditor(); guardarItem(); })),
    el("h3", {textContent: "Camadas"}),
    el("div", {classe: "botoes"}, botao("＋ Texto", () => novaCamada("texto")), botao("＋ Imagem", () => novaCamada("imagem"))),
    el("div", {classe: "lista"}, ...i.camadas.map(c => botao(NOMES[c.tipo] + (c.texto ? ": " + c.texto.slice(0, 20) : ""),
      () => { edMarcado = c.id; painelEditor(); previaEditor(); })))].filter(Boolean));
}

function mensagemEditor(d) {
  if (d.tipo === "pronto") { edQuadro.pronto = true; return previaEditor(); }
  const i = item(editando);
  if (!i) return;
  if (d.tipo === "selecionar") { edMarcado = d.id; painelEditor(); previaEditor(); }
  if (d.tipo === "luz") {
    const luz = efeitosDoItem(i).find(x => x.id === d.id);
    if (!luz) return;
    Object.assign(luz, {ax: d.ax, ay: d.ay});
    guardarItem();
    painelEditor();
  }
  if (d.tipo === "mover") {
    Object.assign(i.camadas.find(c => c.id === d.id), {x: d.x, y: d.y, tamanho: d.tamanho});
    guardarItem();
    painelEditor();
  }
}

// ---------- Lançador e Ajustes ----------

function cartao(titulo, ...partes) { return el("div", {classe: "cartao"}, el("h3", {textContent: titulo}), ...partes); }
function texto(t) { return el("p", {classe: "fraco", textContent: t}); }
async function opcao(nome, valor) { S = await chamar("opcao", nome, valor); aplicarTema(); desenharBusca(); }

const TEMAS_DA_BUSCA = [["vidro", "Vidro líquido"], ["cristal", "Cristal"], ["fosco", "Fosco"], ["escuro", "Escuro"],
  ["claro", "Claro"], ["solido", "Sólido"], ["gradiente", "Gradiente"], ["contorno", "Contorno"], ["neon", "Neon"],
  ["linha", "Régua"], ["nenhum", "Sem fundo"]];
const EXEMPLOS = [{nome: "Paint", detalhe: "Programa", tipo: "programa"}, {nome: "Terminal", detalhe: "Programa", tipo: "programa"},
  {nome: "Documentos", detalhe: "Pasta", tipo: "arquivo"}, {nome: "1.234,56 * 2 = 2.469,12", detalhe: "Enter copia", tipo: "conta"},
  {nome: "github.com", detalhe: "Abrir no navegador", tipo: "site"}, {nome: "Pesquisar na web", detalhe: "clima amanhã", tipo: "web"},
  {nome: "Bloco de Notas", detalhe: "Programa", tipo: "programa"}, {nome: "Calculadora", detalhe: "Programa", tipo: "programa"},
  {nome: "Explorador de Arquivos", detalhe: "Programa", tipo: "programa"}, {nome: "Configurações", detalhe: "Programa", tipo: "programa"}];
let quadroBusca = null, buscaTempo = null, buscaDesenhada = false;

function fundoDaPrevia() {
  const m = S.monitores.find(x => x.principal) || S.monitores[0];
  const i = item(S.telas[m.id].fundo);
  if (i && i.tipo === "imagem" && i.existe) return i.url;
  if (i && i.tipo === "animado") {
    const c = el("canvas", {width: 960, height: 600});
    Animados.desenhar(i.url, c, i.ajustes.opcoes);
    return c.toDataURL("image/jpeg", .9);
  }
  return S.fundo_windows[m.id] || "";
}
function enviarBusca() {
  if (!quadroBusca || !quadroBusca.pronto) return;
  const b = S.busca, palco = $("lanc_previa");
  const largura = b.largura, altura = 72 + b.resultados * 48 + 14;  // o mesmo tamanho da janela
  const k = Math.min(1, (palco.clientWidth - 24) / largura, (palco.clientHeight - 24) / altura);
  Object.assign(quadroBusca.iframe.style, {width: largura + "px", height: altura + "px", transform: `scale(${k})`,
    left: (palco.clientWidth - largura * k) / 2 + "px", top: (palco.clientHeight - altura * k) / 2 + "px"});
  quadroBusca.iframe.contentWindow.postMessage({tipo: "busca", estilo: b, fundo: quadroBusca.fundo, base: MIDIA, itens: EXEMPLOS}, "*");
}
function mudarBusca(chave, valor) {
  S.busca[chave] = valor;
  enviarBusca();
  clearTimeout(buscaTempo);
  buscaTempo = setTimeout(() => chamar("busca_salvar", S.busca), 300);
}
function montarBusca() {
  if (dormindo || !$("lancador").classList.contains("ativa")) return;
  const fundo = fundoDaPrevia();
  if (!quadroBusca) {
    const atras = el("img", {classe: "atras", alt: ""}), iframe = el("iframe", {src: S.busca_url});
    atras.style.filter = "brightness(.8)";
    $("lanc_previa").replaceChildren(atras, iframe);
    quadroBusca = {iframe, atras, pronto: false};
  }
  quadroBusca.fundo = fundo;
  quadroBusca.atras.src = fundo;
  quadroBusca.atras.hidden = !fundo;
  enviarBusca();
}
function desenharBusca() {
  const b = S.busca;
  const redesenha = (chave, valor) => { mudarBusca(chave, valor); desenharBusca(); };
  const dica = el("input", {type: "text", value: b.dica, maxLength: 60});
  dica.oninput = () => mudarBusca("dica", dica.value);
  $("lanc").replaceChildren(
    el("h3", {textContent: "Aparência"}),
    el("div", {classe: "ladrilhos"}, ...TEMAS_DA_BUSCA.map(([v, t]) => el("button",
      {classe: "ladrilho" + (b.tema === v ? " ativo" : ""), onclick: () => { Object.assign(b, S.busca_estilos[v]); redesenha("tema", v); }},
      el("div", {classe: "ladrilho-palco"}, el("span", {classe: "amostra-busca a-" + v}, "Buscar")), el("small", {}, t)))),
    marca("Fundo transparente", b.transparente, v => redesenha("transparente", v)),
    ...(b.transparente ? [] : [
      seletorDeCor("Cor do fundo", b.cor, v => mudarBusca("cor", v)),
      b.tema === "gradiente" ? seletorDeCor("Segunda cor", b.cor2, v => mudarBusca("cor2", v)) : "",
      faixa("Opacidade do fundo", b.opacidade, 0, 100, 1, v => mudarBusca("opacidade", v)),
      ...(["vidro", "cristal", "fosco", "contorno", "linha"].includes(b.tema) ? [faixa("Desfoque", b.desfoque, 0, 40, 1, v => mudarBusca("desfoque", v))] : []),
      ...(["vidro", "cristal"].includes(b.tema) ? [faixa("Refração", b.refracao, 0, 100, 1, v => mudarBusca("refracao", v))] : [])]),
    seletorDeCor("Cor do texto", b.texto_cor, v => mudarBusca("texto_cor", v)),
    seletorDeCor("Destaque", b.destaque, v => mudarBusca("destaque", v)),
    faixa("Cantos", b.raio, 0, 40, 1, v => mudarBusca("raio", v)),
    seletorDeFonte(b.fonte, v => mudarBusca("fonte", v)),
    faixa("Letra da busca", b.letra, 14, 32, 1, v => mudarBusca("letra", v)),
    faixa("Largura", b.largura, 420, 1100, 10, v => mudarBusca("largura", v)),
    faixa("Resultados", b.resultados, 3, 10, 1, v => mudarBusca("resultados", v)),
    escolha("Monitor", [["", "Onde está o mouse"], ...S.monitores.map((m, n) => [m.id, "Tela " + (n + 1)])], b.monitor, v => mudarBusca("monitor", v)),
    faixa("Posição horizontal", b.pos_x, 0, 100, 1, v => mudarBusca("pos_x", v)),
    faixa("Posição vertical", b.pos_y, 0, 100, 1, v => mudarBusca("pos_y", v)),
    marca("Mostrar ícones", b.icones, v => mudarBusca("icones", v)),
    campo("Texto de ajuda", dica),
    el("h3", {textContent: "Atalho"}),
    escolha("Abrir com", Object.entries(S.atalhos), S.atalho, v => opcao("atalho", v)),
    marca("Ignorar em jogo ou vídeo em tela cheia", S.ignorar_tela_cheia, v => opcao("ignorar_tela_cheia", v)),
    S.atalho_erro ? el("p", {classe: "fraco", textContent: S.atalho_erro, style: "color:var(--negativo)"}) : "",
    texto("Contas: 200+10%, raiz(81). Endereços abrem no navegador. ↑ ↓ escolhem, Enter abre, Esc fecha."));
  $("lanc_acoes").replaceChildren(botao("Abrir a busca de verdade", () => chamar("busca_abrir"), "primario"));
  montarBusca();
}

// ---------- Barra de tarefas ----------

let B = null, barraTempo = null;
const rgbaDe = (cor, a) => `rgba(${[1, 3, 5].map(i => parseInt(cor.slice(i, i + 2), 16)).join()},${a})`;
function previaDaBarra() {
  for (const [onde, janela] of [["area", false], ["janela", true]]) {
    const alvo = $("previa_" + onde);
    if (!alvo) continue;
    const estado = B.ajustes[onde], ligado = B.ajustes.ligado;
    const barraMini = el("div", {classe: "mini-barra"}, el("div", {classe: "icones"}, el("i"), el("i"), el("i"), el("i"), el("i")), el("span", {textContent: "14:32"}));
    const tom = rgbaDe(estado.cor, ligado ? estado.forca / 100 * .5 : 0);
    barraMini.style.background = `linear-gradient(${tom},${tom}),#1c1c1f`;
    barraMini.style.opacity = ligado ? estado.opacidade / 100 : 1;
    if (ligado) Object.assign(barraMini.style, {left: (estado.margem_x || 0) / 4 + "px", right: (estado.margem_x || 0) / 4 + "px",
      bottom: (estado.margem_y || 0) + "px", borderRadius: (estado.raio || 0) + "px"});
    alvo.replaceChildren(janela ? el("div", {classe: "mini-janela", textContent: "Janela maximizada"}) : "", barraMini);
    const fundo = fundoDaPrevia();
    if (fundo) alvo.style.backgroundImage = `url("${fundo}")`;
  }
}
function mudarBarra(ver = null) {
  previaDaBarra();
  clearTimeout(barraTempo);
  barraTempo = setTimeout(() => chamar("barra_salvar", B.ajustes, ver), 150);
}
async function desenharBarra(novo) {
  B = novo || await chamar("barra_estado");
  const a = B.ajustes, w = B.windows;
  const grupo = (titulo, onde) => {
    const estado = a[onde];
    return secao(titulo,
      faixa("Opacidade da barra", estado.opacidade, 5, 100, 1, v => { estado.opacidade = v; mudarBarra(onde); }),
      faixa("Cantos arredondados", estado.raio || 0, 0, 40, 1, v => { estado.raio = v; mudarBarra(onde); }),
      faixa("Folga em cima e embaixo", estado.margem_y || 0, 0, 12, 1, v => { estado.margem_y = v; mudarBarra(onde); }),
      faixa("Encurtar os lados", estado.margem_x || 0, 0, 600, 5, v => { estado.margem_x = v; mudarBarra(onde); }),
      seletorDeCor("Cor", estado.cor, v => { estado.cor = v; if (!estado.forca) estado.forca = 60; mudarBarra(onde); }),
      faixa("Força da cor", estado.forca, 0, 100, 1, v => { estado.forca = v; mudarBarra(onde); }),
      texto(onde === "area" ? "Vale quando não há janela maximizada. Ao mexer aqui, a barra mostra o resultado por 8 segundos."
                            : "Vale com uma janela maximizada no monitor. Ao mexer aqui, a barra mostra o resultado por 8 segundos."));
  };
  const windows = (rotulo, nome, opcoes) => escolha(rotulo, opcoes, String(w[nome]), async v => {
    desenharBarra(await chamar("barra_opcao", nome, +v).catch(() => null));
  });
  const simNao = [["0", "Não"], ["1", "Sim"]];
  const estilos = [["Normal", {opacidade: 100, forca: 0, raio: 0, margem_x: 0, margem_y: 0}],
    ["Ilha flutuante", {opacidade: 92, forca: 0, raio: 18, margem_x: 0, margem_y: 3}],
    ["Discreta", {opacidade: 35, forca: 0, raio: 0, margem_x: 0, margem_y: 0}]];
  const transparente = a.ligado && a.transparente;
  $("barra_opcoes").replaceChildren(...[
    secao("Fundo transparente",
      marca("Só os ícones, sem o fundo", transparente, async v => {
        a.transparente = v;
        if (v) a.ligado = true;
        clearTimeout(barraTempo);
        desenharBarra(await chamar("barra_salvar", a));
      }),
      texto("O WinHub carrega um componente próprio dentro do Explorer. Ao fechar o programa, o fundo volta."),
      B.aviso ? el("div", {classe: "alerta", textContent: B.aviso}) : null),
    transparente ? null : secao("Efeito",
      marca("Controlar a barra", a.ligado, v => { a.ligado = v; mudarBarra(); }),
      faixa("Opacidade com o mouse em cima", a.passar || 0, 0, 100, 1, v => { a.passar = v; mudarBarra(); }),
      empilhado("Estilo pronto", el("div", {classe: "segmentos"}, ...estilos.map(([nome, p]) => botao(nome, () => {
        a.ligado = true;
        Object.assign(a.area, p);
        Object.assign(a.janela, p);
        a.passar = nome === "Discreta" ? 100 : 0;
        mudarBarra();
        desenharBarra(B);
      }, a.ligado && Object.keys(p).every(k => a.area[k] === p[k]) ? "ativo" : "")))),
      empilhado("Área de trabalho e janela iguais", botao("Copiar para a janela", () => { a.janela = copia(a.area); mudarBarra(); desenharBarra(B); }))),
    transparente ? null : grupo("Na área de trabalho", "area"),
    transparente ? null : grupo("Com janela maximizada", "janela"),
    secao("Comportamento do Windows",
      windows("Ícones", "alinhamento", [["0", "À esquerda"], ["1", "No centro"]]),
      windows("Pesquisa", "pesquisa", [["0", "Escondida"], ["1", "Só ícone"], ["2", "Caixa"], ["3", "Ícone e texto"]]),
      windows("Visão de tarefas", "visao_tarefas", simNao),
      windows("Segundos no relógio", "segundos", simNao),
      windows("Agrupar janelas", "agrupar", [["0", "Sempre"], ["1", "Quando lotar"], ["2", "Nunca"]]),
      windows("Em todos os monitores", "todos_monitores", simNao),
      windows("Esconder sozinha", "ocultar", simNao),
      windows("Botões nos monitores", "botoes_monitores", [["0", "Em todas as barras"], ["1", "Principal e onde está aberto"], ["2", "Só onde está aberto"]]),
      windows("Números de avisos", "avisos", simNao),
      windows("Piscar quando chamar", "piscar", simNao),
      windows("Canto “mostrar área de trabalho”", "mostrar_area", simNao),
      windows("“Finalizar tarefa” no botão direito", "finalizar", simNao),
      windows("Cor de destaque na barra", "cor_destaque", simNao),
      windows("Tema do Windows", "tema_claro", [["0", "Escuro"], ["1", "Claro"]]),
      windows("Efeitos de transparência", "transparencia", simNao)),
    texto("A opacidade vale para a barra inteira, ícones juntos. Encurtar os lados corta o que estiver nas pontas. As opções do Windows continuam valendo com o WinHub fechado.")].filter(Boolean));
  previaDaBarra();
}

const claroNoWindows = matchMedia("(prefers-color-scheme: light)");
// cor dos botões e detalhes: vazio é o verde-água do tokens.css
const CORES = [["", "Verde-água"], ["#6e8bff", "Azul"], ["#3ecf8e", "Verde"], ["#c792ff", "Roxo"],
  ["#ff5d6c", "Vermelho"], ["#ffb347", "Laranja"], ["#ff6ac1", "Rosa"], ["#4fd8ee", "Ciano"]];
function aplicarCor() {
  const s = document.documentElement.style, c = S.cor_destaque;
  const nomes = ["--destaque", "--destaque-forte", "--destaque-texto", "--destaque-veu", "--sobre-destaque"];
  if (!c) return nomes.forEach(n => s.removeProperty(n));
  // o texto em cima da cor é escuro ou branco, o que tiver mais contraste
  const [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255)
    .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
  const clara = .2126 * r + .7152 * g + .0722 * b > .18;
  [c, `color-mix(in srgb, ${c} 82%, #000)`, `color-mix(in srgb, ${c} 65%, var(--tinta))`,
    `color-mix(in srgb, ${c} 18%, transparent)`, clara ? "#07091a" : "#ffffff"].forEach((v, i) => s.setProperty(nomes[i], v));
}
function escolherCor(valor) {
  const livre = el("input", {type: "color", title: "Outra cor", value: valor || "#00a799"});
  const bolas = CORES.map(([v, nome]) => el("button", {type: "button", title: nome}));
  const marcar = v => {
    bolas.forEach((b, i) => b.setAttribute("aria-pressed", CORES[i][0] === v));
    livre.classList.toggle("ativa", !CORES.some(([x]) => x === v));
  };
  const usar = async v => { marcar(v); await opcao("cor_destaque", v); };
  bolas.forEach((b, i) => { b.style.background = CORES[i][0] || "#00a799"; b.onclick = () => usar(CORES[i][0]); });
  livre.onchange = () => usar(livre.value);
  marcar(valor);
  return [el("span", {classe: "rotulo", textContent: "Cor dos botões e detalhes"}), el("div", {classe: "cores"}, ...bolas, livre)];
}
function aplicarTema() {
  const claro = S.tema === "claro" || (S.tema === "sistema" && claroNoWindows.matches);
  document.documentElement.dataset.tema = claro ? "claro" : "escuro";
  aplicarCor();
}
claroNoWindows.addEventListener("change", () => { if (S) { aplicarTema(); chamar("tema_janela"); } });
// Ajustes: a mesma janela do Stream Hub (abas; idioma e aparência valem no clique, o resto ao Salvar)
function segmentos(rotulo, opcoes, valor, aoMudar) {
  const grupo = el("div", {classe: "segmentos cheio"}, ...opcoes.map(([v, t]) => el("button", {type: "button", textContent: t,
    classe: v === valor ? "ativo" : "", onclick: ev => {
      grupo.querySelectorAll("button").forEach(b => b.classList.toggle("ativo", b === ev.currentTarget));
      aoMudar(v);
    }})));
  return [el("span", {classe: "rotulo", textContent: rotulo}), grupo];
}
function abrirAjustes() {
  const escolhido = {inicia: S.inicia, pausar: S.pausar, travar_widgets: S.travar_widgets, autoatualizar: S.autoatualizar};
  const chave = (nome, rotulo) => {
    const i = el("input", {type: "checkbox", checked: !!escolhido[nome]});
    i.onchange = () => escolhido[nome] = i.checked;
    return el("label", {classe: "chave"}, i, rotulo);
  };
  const aviso = el("p", {classe: "fraco", role: "status"});
  const procurar = el("button", {type: "button", textContent: "Procurar atualizações", onclick: async () => {
    aviso.textContent = tr("procurando…");
    const u = await chamar("procurar_atualizacao").catch(() => null);
    aviso.textContent = u ? tr(u.texto) : "";
    if (!u || !u.nova || !u.pode_instalar) return;
    if (!await perguntar(`Versão ${u.nova} disponível`, `Você está na ${u.atual}. Atualizar agora? O WinHub fecha e abre de novo sozinho.`, "Atualizar")) return;
    aviso.textContent = tr("baixando a atualização…");
    aviso.textContent = tr(await chamar("atualizar_agora").catch(() => "") || "");
  }});
  const abas = [["Geral", [
    // o nome de cada idioma fica no próprio idioma: o caractere invisível impede a tradução
    ...segmentos("Idioma", [["auto", "Windows"], ["pt", "Português\u200b"], ["en", "English"], ["es", "Español"]], S.idioma,
      v => chamar("opcao", "idioma", v)),
    ...segmentos("Aparência", [["sistema", "Sistema"], ["claro", "Claro"], ["escuro", "Escuro"]], S.tema, v => opcao("tema", v)),
    ...escolherCor(S.cor_destaque),
    chave("inicia", "Iniciar junto com o Windows"),
    chave("pausar", "Pausar o fundo quando uma janela cobrir o monitor"),
    chave("travar_widgets", "Travar o cartão de mídia")]],
  ["Versão", [texto("Versão " + S.versao), chave("autoatualizar", "Atualizar sozinho"),
    el("div", {classe: "botoes"}, procurar), aviso]],
  ["Privacidade", [texto("Seus arquivos e ajustes ficam na pasta dados, neste computador."),
    texto("A internet é usada para atualizações, para o clima da cidade escolhida (Open-Meteo, CC BY 4.0), para as cotações dos widgets de mercado e nas buscas que você pedir."),
    texto("Com a busca em liquid glass, a parte da tela atrás dela é fotografada só na memória para fazer o efeito.")]]];
  const paineis = abas.map(([, partes], n) => el("div", {classe: "painel-aba", hidden: n > 0}, ...partes));
  const guias = abas.map(([nome], n) => el("button", {type: "button", textContent: nome, classe: n ? "" : "ativa", onclick: () => {
    guias.forEach((g, k) => g.classList.toggle("ativa", k === n));
    paineis.forEach((p, k) => p.hidden = k !== n);
  }}));
  const d = el("dialog", {classe: "ajustes"}, el("form", {method: "dialog"}, el("h2", {textContent: "Ajustes"}),
    el("div", {classe: "guias"}, ...guias), ...paineis,
    el("div", {classe: "dialogo-botoes"}, el("button", {value: "nao", textContent: "Cancelar"}),
      el("button", {value: "sim", textContent: "Salvar", classe: "primario"}))));
  document.body.append(d);
  d.showModal();
  d.onclose = async () => {
    d.remove();
    if (d.returnValue !== "sim") return;
    for (const [nome, v] of Object.entries(escolhido)) if (v !== !!S[nome]) await opcao(nome, v);
  };
}

// ---------- geral ----------

let dormindo = false;
window.dormir = () => {
  dormindo = true;
  for (const id of ["palco", "ed_moldura", "itens", "lanc_previa", "barra_opcoes", "bib_painel", "previa_area", "previa_janela"]) $(id).replaceChildren();
  quadroBusca = null;
  delete $("palco").dataset.assinatura;
  quadros.clear();
  edQuadro = null;
};
window.acordar = async () => {
  if (!dormindo) return;
  dormindo = false;
  S = await chamar("estado");
  desenharTudo();
};

function desenharTudo() {
  if (dormindo) return;
  if (!S.monitores.some(m => m.id === monitor)) monitor = S.monitores[0].id;
  $("versao").textContent = "v" + S.versao;
  cabecalho();
  desenharCatalogo();
  montarPalco();
  desenharPainel();
  atualizarPrevias();
  desenharBiblioteca();
  aplicarTema();
  desenharBusca();
  if ($("barra").classList.contains("ativa")) desenharBarra();
  if ($("editor").classList.contains("ativa")) desenharEditor();
}

function cabecalho() {
  const aba = document.querySelector(".aba.ativa");
  $("titulo").textContent = aba.dataset.titulo;
  $("subtitulo").textContent = $("subtitulo").title = aba.dataset.sub;
  document.querySelectorAll(".acoes").forEach(a => a.classList.toggle("ativa", a.dataset.de === aba.id));
}
function abrirAba(nome) {
  sessionStorage.aba = nome;  // trocar o idioma recarrega a página: volta para onde estava
  document.querySelectorAll("nav>button").forEach(b => b.classList.toggle("ativa", b.dataset.aba === nome));
  document.querySelectorAll(".aba").forEach(a => a.classList.toggle("ativa", a.id === nome));
  cabecalho();
  desenharCatalogo();
  if (nome === "telas") { encaixarPalco(); desenharPainel(); atualizarPrevias(); }
  if (nome === "editor") { edMarcado = null; desenharEditor(); }
  if (nome === "biblioteca") desenharBiblioteca();
  if (nome === "lancador") desenharBusca();
  if (nome === "barra") desenharBarra();
}

document.querySelectorAll("nav>button").forEach(b => b.onclick = () => abrirAba(b.dataset.aba));
document.querySelectorAll(".lado").forEach(b => b.onclick = () => b.classList.toggle("fechado", document.body.classList.toggle(b.dataset.lado)));
$("desfazer").onclick = desfazer;
$("ajustes_abrir").onclick = abrirAjustes;
$("busca").oninput = desenharBiblioteca;
$("importar").onclick = async () => {
  const r = await chamar("importar");
  S = r.estado;
  desenharTudo();
  if (r.novos.length || r.recusados.length) avisar(`${r.novos.length} importado(s)` + (r.recusados.length ? `, ${r.recusados.length} recusado(s)` : ""));
};
$("ed_item").onchange = e => { editando = e.target.value; edMarcado = null; desenharEditor(); };
$("ed_copia").onclick = async () => {
  const r = await chamar("duplicar", editando);
  S = r.estado;
  editando = r.id;
  desenharTudo();
  avisar("Cópia criada.");
};
addEventListener("message", mensagem);
// a área central muda de tamanho com a janela e quando uma lateral é escondida
const tamanhos = new ResizeObserver(() => {
  if (!S || dormindo) return;
  if ($("telas").classList.contains("ativa")) { encaixarPalco(); atualizarPrevias(); }
  if ($("editor").classList.contains("ativa")) desenharEditor();
  if ($("lancador").classList.contains("ativa")) enviarBusca();
});
tamanhos.observe($("palco"));
for (const id of ["ed_moldura", "lanc_palco"]) tamanhos.observe(id === "ed_moldura" ? $(id).parentElement : $(id));
addEventListener("keydown", e => {
  if (e.target.matches("input,textarea,select") || !$("telas").classList.contains("ativa")) return;
  if (e.key.startsWith("Arrow") || e.key === "Delete" || (e.ctrlKey && e.key === "z")) {
    e.preventDefault();
    tecla(e.key, e.shiftKey, e.ctrlKey);
  }
});
let saida;
function marcarArraste() {
  document.body.classList.add("arrastando");
  clearTimeout(saida);
  saida = setTimeout(() => document.body.classList.remove("arrastando"), 250);
}
addEventListener("dragover", e => { e.preventDefault(); marcarArraste(); });
addEventListener("drop", e => { e.preventDefault(); document.body.classList.remove("arrastando"); });
window.importados = importados;
// os desenhos (fundos, partes do relógio) e as fontes vêm do mesmo servidor local da cena
let MIDIA = "";
const fontesNoPrograma = new Set();
function familiaNoPrograma(nome) {
  if (!nome || !nome.startsWith("arquivo:")) return `"${nome || "Segoe UI"}"`;
  const arquivo = nome.slice(8), apelido = "f_" + arquivo.replace(/\W/g, "_");
  if (!fontesNoPrograma.has(apelido)) {
    fontesNoPrograma.add(apelido);
    new FontFace(apelido, `url("${MIDIA}/fontes/${encodeURIComponent(arquivo)}")`).load()
      .then(f => document.fonts.add(f)).catch(() => fontesNoPrograma.delete(apelido));
  }
  return `"${apelido}","Segoe UI"`;
}
const carregarScript = src => new Promise((ok, falha) => document.head.append(el("script", {src, onload: ok, onerror: falha})));
addEventListener("pywebviewready", async () => {
  S = await chamar("estado");
  MIDIA = S.cena_url.split("/cena/")[0];
  for (const css of ["molduras", "paineis"])
    document.head.append(el("link", {rel: "stylesheet", href: `${MIDIA}/cena/${css}.css`}));
  await Promise.all(["idioma", "animados", "relogio", "vidro", "molduras", "paineis"].map(n => carregarScript(`${MIDIA}/cena/${n}.js`)));
  traduzirPagina(document.body);
  const voltar = sessionStorage.aba;
  desenharTudo();
  if (voltar) abrirAba(voltar);
});
