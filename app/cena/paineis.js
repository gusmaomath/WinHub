// Desenhos dos widgets de computador e de mercado. Usado na área de trabalho e nas miniaturas do programa.
"use strict";
const Paineis = (() => {
  const SISTEMA = [["linhas", "Linhas"], ["numero", "Números"], ["anel", "Anéis"], ["arco", "Arcos"],
    ["segmentos", "Blocos"], ["historico", "Gráfico"], ["colunas", "Colunas"], ["texto", "Só texto"]];
  const MERCADO = [["lista", "Lista"], ["cartoes", "Cartões"], ["chips", "Pílulas"], ["destaque", "Destaque"],
    ["colunas", "Colunas"], ["letreiro", "Letreiro"], ["texto", "Uma linha"]];
  const LADO_A_LADO = ["numero", "anel", "arco", "colunas", "historico"];
  const historicos = new Map();  // leituras reais dos últimos minutos, para o gráfico

  const no = (tag, classe, texto) => {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined) e.textContent = window.tr ? tr(texto) : texto;
    return e;
  };
  const br = (n, casas = 0) => n.toLocaleString("pt-BR", {maximumFractionDigits: casas});
  const taxa = b => b >= 1048576 ? br(b / 1048576, 1) + " MB/s" : br(b / 1024) + " KB/s";
  const duracao = s => s >= 86400 ? `${Math.floor(s / 86400)} d ${Math.floor(s / 3600) % 24} h`
                                  : `${Math.floor(s / 3600)} h ${Math.floor(s / 60) % 60} min`;

  // [rótulo, detalhe, porcentagem (ou null), valor curto]; null = este PC não informa
  function medida(nome, s) {
    const g = s.gpu || null, semPlaca = s.gpu === false, gb = v => br(v, 1) + " GB";
    switch (nome) {
      case "cpu": return ["CPU", "", s.cpu, s.cpu + "%"];
      case "memoria": return ["Memória", `${br(s.usada, 1)} ${window.tr ? tr("de") : "de"} ${gb(s.total)}`, s.memoria, s.memoria + "%"];
      case "gpu": return semPlaca ? null : ["GPU", "", g ? g.uso : 0, g ? g.uso + "%" : "…"];
      case "gpu_temp": return semPlaca ? null : ["Temp.", "", g ? Math.min(g.temperatura, 100) : 0, g ? g.temperatura + "°" : "…"];
      case "vram": return semPlaca ? null : ["VRAM", g ? `${br(g.usada, 1)} ${window.tr ? tr("de") : "de"} ${gb(g.total)}` : "",
                                             g ? Math.round(100 * g.usada / g.total) : 0, g ? gb(g.usada) : "…"];
      case "disco": return ["Disco C:", `${br(s.disco_livre)} GB livres`, s.disco, s.disco + "%"];
      case "rede": return ["Rede", "", null, `↓ ${taxa(s.desce)}  ↑ ${taxa(s.sobe)}`];
      case "ligado": return ["Ligado há", "", null, duracao(s.ligado)];
      case "lixeira": return s.lixeira ? ["Lixeira", "", null, `${br(s.lixeira.itens)} itens · ${br(s.lixeira.gb, 1)} GB`] : null;
      case "bateria": return s.bateria == null ? null : ["Bateria", "", s.bateria, s.bateria + "%"];
      case "cpu_clock": return s.cpu_mhz ? ["Clock CPU", "", null, br(s.cpu_mhz / 1000, 2) + " GHz"] : null;
      case "ram_clock": return s.memoria_mhz ? ["Clock RAM", "", null, s.memoria_mhz + " MHz"] : null;
      case "gpu_clock": return daPlaca("Clock GPU", g && g.clock, v => v + " MHz");
      case "vram_clock": return daPlaca("Clock VRAM", g && g.clock_mem, v => v + " MHz");
      case "gpu_watts": return daPlaca("Consumo GPU", g && g.watts, v => v + " W");
      case "gpu_fan": return daPlaca("Ventoinha", g && g.ventoinha, v => v + "%", g && g.ventoinha);
      case "disco_atividade": return s.disco_atividade == null ? null : ["Disco em uso", "", s.disco_atividade, s.disco_atividade + "%"];
      case "disco_leitura": return s.leitura == null ? null : ["Leitura", "", null, taxa(s.leitura)];
      case "disco_gravacao": return s.gravacao == null ? null : ["Gravação", "", null, taxa(s.gravacao)];
      case "processos": return s.processos ? ["Processos", "", null, br(s.processos)] : null;
      case "ping": return s.ping == null ? null : ["Ping", "", null, s.ping + " ms"];
    }
    return null;

    // o que só a placa NVIDIA informa: sem ela (ou sem o sensor) o item não aparece
    function daPlaca(rotulo, v, texto, parte = null) {
      return semPlaca || (g && v == null) ? null : [rotulo, "", g ? parte : null, g ? texto(v) : "…"];
    }
  }

  const ARCO = "M 14 80 A 42 42 0 1 1 86 80";
  function svg(tag, atributos, pai) {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
    if (pai) pai.append(e);
    return e;
  }
  function grafico(valores) {
    const g = svg("svg", {viewBox: "0 0 100 32", preserveAspectRatio: "none", class: "grafico"});
    const pontos = valores.map((v, i) => `${(i * 100 / Math.max(1, valores.length - 1)).toFixed(1)},${(31 - v * .3).toFixed(1)}`);
    if (pontos.length > 1) {
      const inicio = pontos[0].split(",")[0];
      svg("polygon", {points: `${inicio},32 ${pontos.join(" ")} 100,32`, class: "area"}, g);
      svg("polyline", {points: pontos.join(" "), class: "traco"}, g);
    }
    return g;
  }

  function item(estiloDe, [rotulo, detalhe, parte, valor], historia) {
    const i = no("div", "pm" + (parte === null ? " solta" : ""));
    const topo = () => {
      const t = no("div", "pm-topo");
      t.append(no("span", "pm-rotulo", rotulo), no("span", "pm-valor", valor));
      return t;
    };
    if (parte === null) {
      i.append(topo());
    } else if (estiloDe === "linhas" || estiloDe === "segmentos") {
      const b = no("div", estiloDe === "linhas" ? "pm-barra" : "pm-blocos");
      b.style.setProperty("--parte", parte + "%");
      if (estiloDe === "segmentos")
        for (let n = 0; n < 20; n++) b.append(no("i", n < Math.round(parte / 5) ? "aceso" : ""));
      i.append(topo(), b);
      if (detalhe) i.append(no("div", "pm-detalhe", detalhe));
    } else if (estiloDe === "anel") {
      const a = no("div", "pm-anel");
      a.style.setProperty("--parte", parte + "%");
      a.append(no("span", "pm-valor", valor));
      i.append(a, no("div", "pm-rotulo", rotulo));
    } else if (estiloDe === "arco") {
      const g = svg("svg", {viewBox: "0 0 100 84", class: "pm-arco"});
      svg("path", {d: ARCO, class: "trilho", pathLength: 100}, g);
      if (parte > 0) svg("path", {d: ARCO, class: "cheio", pathLength: 100, "stroke-dasharray": `${parte} 100`}, g);
      const t = svg("text", {x: 50, y: 62, "text-anchor": "middle"}, g);
      t.textContent = valor;
      i.append(g, no("div", "pm-rotulo", rotulo));
    } else if (estiloDe === "historico") {
      i.append(topo(), grafico(historia));
    } else if (estiloDe === "colunas") {
      const c = no("div", "pm-coluna");
      c.style.setProperty("--parte", parte + "%");
      i.append(no("span", "pm-valor", valor), c, no("div", "pm-rotulo", rotulo));
    } else if (estiloDe === "numero") {
      i.append(no("div", "pm-rotulo", rotulo), no("div", "pm-valor", valor));
      if (detalhe) i.append(no("div", "pm-detalhe", detalhe));
    } else {
      i.append(no("span", "pm-rotulo", rotulo), no("span", "pm-valor", valor));
    }
    return i;
  }

  const VAZIO = {cpu: 0, memoria: 0, usada: 0, total: 0, disco: 0, disco_livre: 0, desce: 0, sobe: 0, ligado: 0,
                 bateria: null, gpu: null};

  function sistema(e, caixa, dados) {
    const s = dados || VAZIO, estiloDe = e.estilo === "barra" || !e.estilo ? "linhas" : e.estilo;
    const grupo = no("div", "pms pms-" + estiloDe), soltas = no("div", "pms pms-soltas");
    for (const nome of e.itens || ["cpu", "memoria", "gpu_temp"]) {
      const m = medida(nome, s);
      if (!m) continue;
      const chave = e.id + nome;
      let h = historicos.get(chave);
      if (!h) historicos.set(chave, h = {quando: 0, valores: []});
      if (dados && m[2] !== null && Date.now() - h.quando > 1400) {
        h.quando = Date.now();
        h.valores.push(m[2]);
        if (h.valores.length > 40) h.valores.shift();
      }
      // nos desenhos lado a lado, o que não tem porcentagem vai embaixo, sem alargar o widget
      (m[2] === null && LADO_A_LADO.includes(estiloDe) ? soltas : grupo).append(item(estiloDe, m, e.historia || h.valores));
    }
    caixa.append(grupo);
    if (soltas.childElementCount) caixa.append(soltas);
  }

  function variacaoDe(e, c) {
    const v = no("span", "pc-variacao");
    if (c && c.variacao != null) {
      v.textContent = (c.variacao >= 0 ? "▲ " : "▼ ") + br(Math.abs(c.variacao), 2) + "%";
      if (e.cores_variacao !== false) v.classList.add(c.variacao >= 0 ? "sobe" : "desce");
    }
    return v;
  }

  function mercado(e, caixa, dados) {
    const estiloDe = e.estilo || "lista", grupo = no("div", "pcs pcs-" + estiloDe), ativos = e.ativos || [];
    if (!ativos.length) grupo.append(no("div", "", "Escolha os ativos nas propriedades"));
    const itens = ativos.map(codigo => {
      const c = (dados || {})[codigo], i = no("div", "pc");
      i.append(no("span", "pc-nome", c ? c.nome : codigo.replace("acao:", "")), no("b", "pc-valor", c ? c.valor : "…"),
               variacaoDe(e, c));
      return i;
    });
    if (estiloDe === "letreiro" && itens.length) {
      const fita = no("div", "fita");
      const em = (e.tamanho || 2) * Math.min(innerWidth, innerHeight) / 100;
      const vezes = e.largura ? Math.max(1, Math.ceil(e.largura / 100 * innerWidth / (itens.length * 8 * em))) : 1;
      const metade = () => Array.from({length: vezes}, () => itens.map(i => i.cloneNode(true))).flat();
      fita.append(...metade(), ...metade());  // duas metades iguais para a volta não ter emenda
      const volta = itens.length * vezes * 5;  // a velocidade não muda com a largura
      fita.style.animationDuration = volta + "s";
      fita.style.animationDelay = -(Date.now() / 1000 % volta) + "s";  // continua de onde estava
      grupo.append(fita);
    } else {
      grupo.append(...itens);
    }
    caixa.append(grupo);
  }

  return {SISTEMA, MERCADO, sistema, mercado};
})();
