// Fundos animados do próprio WinHub, desenhados em canvas. Nenhum arquivo externo.
"use strict";
const Animados = (() => {
  // números "aleatórios" fixos: o mesmo desenho a cada vez
  function sorteio(semente) {
    return () => (semente = (semente * 16807) % 2147483647) / 2147483647;
  }
  const degrade = (c, x0, y0, x1, y1, cores) => {
    const g = c.createLinearGradient(x0, y0, x1, y1);
    cores.forEach(([p, cor]) => g.addColorStop(p, cor));
    return g;
  };
  const luz = (c, x, y, r, cor) => {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, cor);
    g.addColorStop(1, "transparent");
    c.fillStyle = g;
    c.fillRect(x - r, y - r, r * 2, r * 2);
  };

  const hex = v => [1, 3, 5].map(i => parseInt(v.slice(i, i + 2), 16));
  const rgba = (cor, alfa) => `rgba(${hex(cor).join()},${Math.min(1, alfa)})`;
  const escurecer = (cor, f) => `rgb(${hex(cor).map(x => Math.round(x * (1 - Math.min(1, f)))).join()})`;

  // o que cada papel deixa mudar: [chave, nome, padrão, mínimo, máximo] ou, com lista, as opções
  const C = (chave, nome, padrao) => ({chave, nome, tipo: "color", padrao});
  const N = (chave, nome, padrao, min, max) => ({chave, nome, tipo: "slider", padrao, min, max});
  const B = (chave, nome, padrao) => ({chave, nome, tipo: "bool", padrao});
  const L = (chave, nome, padrao, opcoes) => ({chave, nome, tipo: "combo", padrao, opcoes});
  const VELOCIDADE = N("velocidade", "Velocidade", 100, 0, 300);
  const OPCOES = {
    areia: [C("ceu", "Céu", "#1d1a22"), C("fundo", "Fundo", "#0b0a0e"), C("dunas", "Dunas", "#2e2836"), C("brilho", "Luz", "#5c4880"),
      N("graos", "Grãos no ar", 260, 0, 700)],
    molhada: [C("fundo", "Areia", "#141317"), C("grao", "Grãos claros", "#a5a29c"), N("textura", "Textura", 100, 20, 250),
      N("movimento", "Movimento", 100, 0, 300)],
    aurora: [C("ceu", "Céu", "#050b1d"), C("horizonte", "Horizonte", "#0b1f2e"), C("cor1", "Luz 1", "#39ef94"), C("cor2", "Luz 2", "#39efe4"),
      C("cor3", "Luz 3", "#b839ef"), N("intensidade", "Intensidade", 100, 10, 300)],
    ondas: [C("cor1", "Cor do alto", "#141a46"), C("cor2", "Cor do meio", "#3b1d5e"), C("cor3", "Cor de baixo", "#7a2d63"),
      C("onda", "Cor das ondas", "#2850be"), N("altura", "Altura das ondas", 100, 0, 300)],
    estrelas: [C("ceu", "Céu", "#02030a"), C("meio", "Meio", "#0a0f25"), C("base", "Horizonte", "#1a1533"),
      N("estrelas", "Estrelas", 420, 50, 900), B("cadente", "Estrela cadente", true)],
    bolhas: [C("fundo", "Fundo", "#101020"), N("tom", "Tom das luzes", 200, 0, 360), N("quantidade", "Quantidade", 14, 3, 30)],
    horizonte: [C("ceu", "Céu", "#0b0522"), C("rosa", "Céu baixo", "#a02a78"), C("sol1", "Sol no alto", "#ffd86b"),
      C("sol2", "Sol embaixo", "#ff3d8a"), C("grade", "Grade", "#78dcff"), C("chao", "Chão", "#1a0634")],
    particulas: [L("estilo", "Movimento", "orbitar", [["orbitar", "Orbitar"], ["subir", "Subir"], ["cair", "Cair"]]), C("fundo", "Fundo", "#070a1c"),
      C("cor1", "Cor 1", "#00a799"), C("cor2", "Cor 2", "#ff5b35"), N("quantidade", "Quantidade", 160, 10, 500), N("brilho", "Brilho", 40, 0, 100)],
    bandeira: [C("cor1", "Cor 1", "#00a799"), C("cor2", "Cor 2", "#f3f1eb"), C("fundo", "Fundo", "#0a0e22"), N("faixas", "Faixas", 7, 2, 15)],
    helice: [C("fundo", "Fundo", "#05070f"), C("cor1", "Fita 1", "#00a799"), C("cor2", "Fita 2", "#ff5b35")],
    tunel: [L("forma", "Forma", "quadrado", [["quadrado", "Quadrados"], ["circulo", "Círculos"]]), C("fundo", "Fundo", "#05020f"),
      C("cor1", "Cor 1", "#00a799"), C("cor2", "Cor 2", "#a02a78"), N("quantidade", "Comprimento", 18, 6, 40), N("torcao", "Torção", 30, 0, 100)],
  };
  Object.values(OPCOES).forEach(lista => lista.push(VELOCIDADE));
  const completas = (tema, escolhidas) => ({...Object.fromEntries((OPCOES[tema] || []).map(x => [x.chave, x.padrao])), ...(escolhidas || {})});

  // o formato (cristas, grãos, pedrinhas) é calculado uma vez por tamanho; trocar a cor só repinta
  const FORMAS = new Map(), GRAOS = new Map();
  function forma(l, a, textura) {
    const chave = [l, a, textura].join();
    if (FORMAS.has(chave)) return FORMAS.get(chave);
    // ruído suave sobre uma grade sorteada
    const r = sorteio(211), grade = Float32Array.from({length: 65536}, r);
    const ruido = (x, y) => {
      const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j;
      const p = (di, dj) => grade[((i + di) & 255) + ((j + dj) & 255) * 256];
      const s = u * u * (3 - 2 * u), q = v * v * (3 - 2 * v);
      return (p(0, 0) * (1 - s) + p(1, 0) * s) * (1 - q) + (p(0, 1) * (1 - s) + p(1, 1) * s) * q;
    };
    const relevo = new Float32Array(l * a), claridade = new Float32Array(l * a);
    // para o movimento, o relevo (suave) e o grão (ponto a ponto) vão separados à placa de vídeo
    const suave = new Uint8Array(l * a * 4), grao = new Uint8Array(l * a * 4);
    let outra = 54321;
    const brilho = () => (outra = (outra * 16807) % 2147483647) / 2147483647;
    const byte = v => v <= 0 ? 0 : v >= 1 ? 255 : Math.round(v * 255);
    const m = Math.max(l, a) / 1920, quantia = textura / 100;
    let semente = 12345;
    const acaso = () => (semente = (semente * 16807) % 2147483647) / 2147483647;
    for (let py = 0; py < a; py++) {
      for (let px = 0; px < l; px++) {
        const x = px / m, y = py / m;
        // cristas curtas e tortas, que somem e voltam, subindo um pouco para a direita
        const torto = (ruido(x / 260, y / 190) - .5) * 80 + (ruido(x / 80, y / 55) - .5) * 24 + (ruido(x / 24, y / 16) - .5) * 8;
        const volta = ((y + x * .14 + torto) / 58) % 1, fase = volta < 0 ? volta + 1 : volta;
        const crista = Math.exp(-((fase - .5) ** 2) / .042), sombra = Math.exp(-((fase - .8) ** 2) / .014);
        const quebra = .4 + ruido(x / 150 + 31, y / 40 + 5) * 1.2;
        const forte = (.2 + ruido(x / 420 + 9, y / 300) * 1.1) * quebra;  // há trechos quase lisos
        const luzGeral = .7 + .55 * ruido(x / 900 + 3, y / 700) + x / 8000;
        // o grão tem uns dois pontos de largura, com um chuvisco fino por cima
        const granulo = ruido(px / (1.7 * Math.max(m, .6)), py / (1.7 * Math.max(m, .6))) - .5;
        const onda = crista * .095 * forte - sombra * .06 * forte, fino = (granulo * .2 + (acaso() - .5) * .13) * quantia;
        let v = onda + fino;
        const ponto = acaso();
        if (ponto > 1 - (.03 + crista * .13 * forte) * quantia) v += .14 + acaso() ** 3 * .8;  // grãos que pegam a luz
        let raro = 0;
        if (ponto < .00028 * quantia) v += raro = .5 + acaso() * .7;
        const n = (py * l + px) * 4;
        suave[n] = byte(luzGeral / 2);
        suave[n + 1] = byte(onda * 3 + .5);
        suave[n + 2] = byte(crista * forte / 2);
        suave[n + 3] = 255;
        grao[n] = byte(fino + .5);
        grao[n + 1] = byte(ponto);
        grao[n + 2] = byte(brilho() ** 3);
        grao[n + 3] = byte(raro / 1.2);
        relevo[py * l + px] = v;
        claridade[py * l + px] = luzGeral;
      }
    }
    const pedras = [];  // claras e soltas, mais juntas à direita
    for (let i = 0; i < 230 * quantia; i++)
      pedras.push([l * (i % 3 ? acaso() : .72 + acaso() * .28), acaso() * a, (.6 + acaso() ** 3 * 2.2) * Math.max(m, .5), .35 + acaso() * .65]);
    const pronta = {relevo, claridade, pedras, suave, grao};
    if (FORMAS.size > 3) FORMAS.delete(FORMAS.keys().next().value);
    FORMAS.set(chave, pronta);
    return pronta;
  }
  function graos(l, a, o) {
    const chave = [l, a, o.fundo, o.grao, o.textura].join();
    if (GRAOS.has(chave)) return GRAOS.get(chave);
    const {relevo, claridade, pedras} = forma(l, a, o.textura);
    const tela = document.createElement("canvas"), c = tela.getContext("2d");
    tela.width = l;
    tela.height = a;
    const imagem = c.createImageData(l, a), d = imagem.data, [r0, g0, b0] = hex(o.fundo), [r1, g1, b1] = hex(o.grao);
    for (let i = 0, n = 0; i < relevo.length; i++, n += 4) {
      const v = relevo[i], luzGeral = claridade[i], sobe = v > 0 ? v : 0, desce = v > 0 ? 0 : v * 4;
      d[n] = r0 * (luzGeral + desce) + (r1 - r0) * sobe;
      d[n + 1] = g0 * (luzGeral + desce) + (g1 - g0) * sobe;
      d[n + 2] = b0 * (luzGeral + desce) + (b1 - b0) * sobe;
      d[n + 3] = 255;
    }
    c.putImageData(imagem, 0, 0);
    soltar(c, pedras, o.grao);
    if (GRAOS.size > 3) GRAOS.delete(GRAOS.keys().next().value);
    GRAOS.set(chave, tela);
    return tela;
  }

  function soltar(c, pedras, cor) {
    for (const [x, y, raio, alfa] of pedras) {
      c.fillStyle = rgba(cor, alfa);
      c.beginPath();
      c.arc(x, y, raio, 0, 6.29);
      c.fill();
    }
  }

  // o movimento: cada ponto lê o relevo e o grão um pouco deslocados, sem cortar a imagem em faixas.
  // A conta da cor é a mesma do desenho parado.
  let placa;  // undefined: ainda não criada; null: sem WebGL
  function criarPlaca() {
    const tela = document.createElement("canvas"), gl = tela.getContext && tela.getContext("webgl", {premultipliedAlpha: false, antialias: false, depth: false});
    if (!gl) return null;
    const fonte = (tipo, texto) => {
      const s = gl.createShader(tipo);
      gl.shaderSource(s, texto);
      gl.compileShader(s);
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, fonte(gl.VERTEX_SHADER, "attribute vec2 a; void main() { gl_Position = vec4(a, 0., 1.); }"));
    gl.attachShader(p, fonte(gl.FRAGMENT_SHADER, `precision highp float;
uniform sampler2D relevo, graos;
uniform vec2 tam, amplitude;
uniform vec3 areia, claro;
uniform float t, m, q;
void main() {
  vec2 px = vec2(gl_FragCoord.x, tam.y - gl_FragCoord.y), p = px / m;
  vec2 d = vec2(sin(p.y * .021 + t * 1.3 + sin(p.x * .006 - t * .4) * 1.5) + .5 * sin(p.y * .057 - t * 2.1 + p.x * .011),
                sin(p.x * .009 - t * .9 + p.y * .013) + .5 * sin(p.x * .023 + t * 1.7 - p.y * .017));
  vec4 r = texture2D(relevo, (px + d * amplitude) / tam);
  // o grão anda junto, sempre lido num ponto inteiro (nítido); o sorteio por ponto faz cada um pular na sua
  // hora, em vez de uma linha inteira pular de uma vez
  vec2 pula = fract(sin(vec2(dot(px, vec2(12.9898, 78.233)), dot(px, vec2(39.346, 11.135)))) * 43758.5453) - .5;
  vec2 onde = floor(px + d * amplitude * .8 + pula) + .5;
  onde = tam - abs(tam - abs(onde));  // na beirada, espelha
  vec4 g = texture2D(graos, onde / tam);
  float luz = r.r * 2., v = (r.g - .5) / 3. + g.r - .5;
  // os grãos que pegam a luz acompanham a crista, acendendo e apagando aos poucos
  v += smoothstep(-.012, .012, g.g - (1. - (.03 + r.b * 2. * .13) * q)) * (.14 + g.b * .8);
  v += g.a * 1.2;
  gl_FragColor = vec4(areia * (luz + min(v, 0.) * 4.) + (claro - areia) * max(v, 0.), 1.);
}`));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
    gl.useProgram(p);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const u = {};
    for (const n of ["relevo", "graos", "tam", "amplitude", "areia", "claro", "t", "m", "q"]) u[n] = gl.getUniformLocation(p, n);
    gl.uniform1i(u.relevo, 0);
    gl.uniform1i(u.graos, 1);
    const texturas = new Map();  // uma dupla por tamanho (um monitor de cada jeito)
    tela.addEventListener("webglcontextlost", () => placa = undefined);
    return {tela, gl, u, texturas};
  }
  function mover(l, a, t, o) {
    if (placa === undefined) placa = criarPlaca();
    if (!placa) return null;
    const {tela, gl, u, texturas} = placa;
    const chave = [l, a, o.textura].join();
    let par = texturas.get(chave);
    if (!par) {
      const {suave, grao} = forma(l, a, o.textura);
      if (texturas.size > 2) {
        const velha = texturas.keys().next().value;
        texturas.get(velha).forEach(x => gl.deleteTexture(x));
        texturas.delete(velha);
      }
      par = [[suave, gl.LINEAR], [grao, gl.NEAREST]].map(([dados, filtro]) => {
        const x = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, x);
        for (const [nome, v] of [[gl.TEXTURE_MIN_FILTER, filtro], [gl.TEXTURE_MAG_FILTER, filtro],
                                 [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, nome, v);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, l, a, 0, gl.RGBA, gl.UNSIGNED_BYTE, dados);
        return x;
      });
      texturas.set(chave, par);
    }
    if (tela.width !== l || tela.height !== a) { tela.width = l; tela.height = a; }
    gl.viewport(0, 0, l, a);
    par.forEach((x, n) => { gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, x); });
    const m = Math.max(l, a) / 1920, forca = o.movimento / 100;
    gl.uniform2f(u.tam, l, a);
    gl.uniform2f(u.amplitude, 12 * m * forca, 9 * m * forca);
    gl.uniform3fv(u.areia, hex(o.fundo).map(v => v / 255));
    gl.uniform3fv(u.claro, hex(o.grao).map(v => v / 255));
    gl.uniform1f(u.t, t % (20 * Math.PI));  // todas as ondas fecham juntas: sem salto na volta
    gl.uniform1f(u.m, m);
    gl.uniform1f(u.q, o.textura / 100);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    return tela;
  }

  const TEMAS = {
    molhada(c, l, a, t, o) {
      if (!l || !a) return;
      // miniaturas, areia parada e máquina sem WebGL: o desenho pronto
      const viva = o.movimento && o.velocidade && Math.max(l, a) >= 700 && mover(l, a, t, o);
      if (!viva) return c.drawImage(graos(l, a, o), 0, 0);
      c.drawImage(viva, 0, 0);
      soltar(c, forma(l, a, o.textura).pedras, o.grao);
    },
    areia(c, l, a, t, o) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, o.ceu], [1, o.fundo]]);
      c.fillRect(0, 0, l, a);
      luz(c, l * .5, a * .45, Math.max(l, a) * .6, rgba(o.brilho, .35));
      // dunas em camadas que se movem devagar
      for (let k = 0; k < 9; k++) {
        const base = a * (.52 + k * .06);
        c.beginPath();
        c.moveTo(0, a);
        for (let x = 0; x <= l + 12; x += 12) {
          const u = x / l;
          c.lineTo(x, base + Math.sin(u * 5 + k * 1.7 + t * .11) * a * .035 + Math.sin(u * 13 - k + t * .07) * a * .012);
        }
        c.lineTo(l, a);
        c.fillStyle = degrade(c, 0, base - a * .05, 0, base + a * .12,
                              [[0, escurecer(o.dunas, k * .075)], [1, "#08070a"]]);
        c.fill();
      }
      const r = sorteio(7);
      c.fillStyle = "rgba(200,190,230,.5)";
      for (let i = 0; i < o.graos; i++) {
        const x = (r() * l + t * (4 + r() * 16)) % l, y = r() * a + Math.sin(t * .4 + i) * 6;
        const s = r() * 1.8 * Math.max(l, a) / 1920;
        c.fillRect(x, y, s, s);
      }
    },
    aurora(c, l, a, t, o) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, o.ceu], [1, o.horizonte]]);
      c.fillRect(0, 0, l, a);
      c.globalCompositeOperation = "lighter";
      [[o.cor1, .30], [o.cor2, .42], [o.cor3, .36]].forEach(([tom, altura], k) => {
        for (let x = 0; x < l; x += 10) {
          const u = x / l;
          const y = a * (altura + Math.sin(u * 4 + t * .18 + k * 2) * .09 + Math.sin(u * 11 - t * .11 + k) * .035);
          const h = a * (.22 + .09 * Math.sin(u * 23 + t * .5 + k * 3));
          c.fillStyle = degrade(c, 0, y - h, 0, y + h * .25,
                                [[0, "transparent"], [.8, rgba(tom, .11 * o.intensidade / 100)], [1, "transparent"]]);
          c.fillRect(x, y - h, 11, h * 1.25);
        }
      });
      c.globalCompositeOperation = "source-over";
    },
    ondas(c, l, a, t, o) {
      c.fillStyle = degrade(c, 0, 0, l, a, [[0, o.cor1], [.55, o.cor2], [1, o.cor3]]);
      c.fillRect(0, 0, l, a);
      for (let k = 0; k < 5; k++) {
        c.beginPath();
        c.moveTo(0, a);
        for (let x = 0; x <= l + 16; x += 16) {
          c.lineTo(x, a * (.5 + k * .09) + Math.sin(x / l * (6 + k) + t * (.25 + k * .06) + k) * a * .06 * o.altura / 100);
        }
        c.lineTo(l, a);
        c.fillStyle = rgba(o.onda, .24);
        c.fill();
      }
    },
    estrelas(c, l, a, t, o) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, o.ceu], [.7, o.meio], [1, o.base]]);
      c.fillRect(0, 0, l, a);
      luz(c, l * .72, a * .3, Math.max(l, a) * .45, "rgba(80,60,160,.22)");
      const r = sorteio(11), escala = Math.max(l, a) / 1920;
      for (let i = 0; i < o.estrelas; i++) {
        const x = r() * l, y = r() * a, s = (r() ** 3 * 2.6 + .4) * escala, fase = r() * 6.28;
        c.globalAlpha = .35 + .65 * Math.abs(Math.sin(t * (.2 + r() * .8) + fase));
        c.fillStyle = r() > .85 ? "#bcd0ff" : "#fff";
        c.beginPath();
        c.arc(x, y, s, 0, 7);
        c.fill();
      }
      c.globalAlpha = 1;
      const volta = t % 11;
      if (o.cadente && volta < 1) {  // estrela cadente
        const x = l * (.15 + volta * .5), y = a * (.1 + volta * .22);
        c.strokeStyle = degrade(c, x - l * .08, y - a * .035, x, y, [[0, "transparent"], [1, `rgba(255,255,255,${1 - volta})`]]);
        c.lineWidth = 2 * escala;
        c.beginPath();
        c.moveTo(x - l * .08, y - a * .035);
        c.lineTo(x, y);
        c.stroke();
      }
    },
    bolhas(c, l, a, t, o) {
      c.fillStyle = o.fundo;
      c.fillRect(0, 0, l, a);
      const r = sorteio(23), m = Math.max(l, a);
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < o.quantidade; i++) {
        const x = l * (r() + .12 * Math.sin(t * (.05 + r() * .1) + i));
        const y = a * (r() + .14 * Math.cos(t * (.04 + r() * .09) + i * 2));
        luz(c, x, y, m * (.12 + r() * .22), `hsla(${o.tom + r() * 160},80%,55%,.33)`);
      }
      c.globalCompositeOperation = "source-over";
    },
    horizonte(c, l, a, t, o) {
      const h = a * .62;
      c.fillStyle = degrade(c, 0, 0, 0, h, [[0, o.ceu], [.65, "#2b0b4e"], [1, o.rosa]]);
      c.fillRect(0, 0, l, h);
      const raio = Math.min(l, a) * .2;
      c.save();
      c.beginPath();
      c.rect(0, 0, l, h);
      c.clip();
      c.fillStyle = degrade(c, 0, h - raio * 1.5, 0, h, [[0, o.sol1], [1, o.sol2]]);
      c.beginPath();
      c.arc(l / 2, h - raio * .45, raio, 0, 7);
      c.fill();
      c.fillStyle = "#3a1060";
      for (let i = 0; i < 6; i++) c.fillRect(0, h - raio * .75 + i * raio * .13, l, raio * .012 * (i + 2));
      c.restore();
      c.fillStyle = degrade(c, 0, h, 0, a, [[0, o.chao], [1, "#05020f"]]);
      c.fillRect(0, h, l, a - h);
      c.strokeStyle = rgba(o.grade, .55);
      c.lineWidth = Math.max(1, a / 900);
      c.beginPath();
      for (let i = 0; i < 16; i++) {
        const p = ((i + (t * .35) % 1) / 16) ** 2.2;
        c.moveTo(0, h + p * (a - h));
        c.lineTo(l, h + p * (a - h));
      }
      for (let i = -12; i <= 12; i++) {
        c.moveTo(l / 2 + i * l * .012, h);
        c.lineTo(l / 2 + i * l * .16, a);
      }
      c.stroke();
    },
    particulas(c, l, a, t, o) {
      c.fillStyle = o.fundo;
      c.fillRect(0, 0, l, a);
      const r = sorteio(31), m = Math.max(l, a);
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < o.quantidade; i++) {
        const u = r(), v = r(), f = .3 + r(), cor = r() > .5 ? o.cor1 : o.cor2;
        let x = u * l, y = v * a;
        if (o.estilo === "subir") y = ((v - t * .02 * f) % 1 + 1) % 1 * a;
        else if (o.estilo === "cair") y = (v + t * .03 * f) % 1 * a;
        else {
          const raio = (.05 + v * .55) * m, ang = u * 6.283 + t * .12 * f;
          x = l / 2 + Math.cos(ang) * raio;
          y = a / 2 + Math.sin(ang) * raio * .55;
        }
        luz(c, x + Math.sin(t * f + i) * 6, y, (2 + r() * 6) * m / 1920 * (1 + o.brilho / 40), rgba(cor, .8));
      }
      c.globalCompositeOperation = "source-over";
    },
    bandeira(c, l, a, t, o) {
      c.fillStyle = o.fundo;
      c.fillRect(0, 0, l, a);
      const x0 = l * .18, larg = l * .64, alt = a * .5, passo = Math.max(3, l / 320);
      for (let x = 0; x < larg; x += passo) {
        const u = x / larg, onda = Math.sin(u * 9 - t * 2) * alt * .08 * u, y = a * .25 + onda;
        const sombra = .25 * Math.max(0, Math.cos(u * 9 - t * 2)) * u;
        for (let k = 0; k < o.faixas; k++) {
          c.fillStyle = escurecer(k % 2 ? o.cor2 : o.cor1, sombra);
          c.fillRect(x0 + x, y + k * alt / o.faixas, passo + 1, alt / o.faixas + 1);
        }
      }
    },
    helice(c, l, a, t, o) {
      c.fillStyle = o.fundo;
      c.fillRect(0, 0, l, a);
      luz(c, l / 2, a / 2, Math.max(l, a) * .5, rgba(o.cor1, .14));
      const passos = 34, raio = l * .08, m = Math.max(l, a) / 1920;
      for (let i = 0; i < passos; i++) {
        const y = a * (i + .5) / passos, f = i * .36 + t * .8, x1 = l / 2 + Math.sin(f) * raio, x2 = l / 2 - Math.sin(f) * raio;
        c.strokeStyle = rgba(o.cor2, .35);
        c.lineWidth = 2 * m;
        c.beginPath();
        c.moveTo(x1, y);
        c.lineTo(x2, y);
        c.stroke();
        for (const [x, cor, frente] of [[x1, o.cor1, Math.cos(f)], [x2, o.cor2, -Math.cos(f)]]) {
          c.fillStyle = rgba(cor, .55 + .45 * Math.max(0, frente));
          c.beginPath();
          c.arc(x, y, (6 + 3 * frente) * m, 0, 7);
          c.fill();
        }
      }
    },
    tunel(c, l, a, t, o) {
      c.fillStyle = o.fundo;
      c.fillRect(0, 0, l, a);
      const m = Math.max(l, a);
      c.lineWidth = Math.max(1, m / 700);
      for (let i = o.quantidade - 1; i >= 0; i--) {
        const p = ((i + t * .25) % o.quantidade) / o.quantidade, raio = p ** 2.4 * m * .75;
        c.strokeStyle = rgba(i % 2 ? o.cor1 : o.cor2, Math.min(1, p * 2));
        c.beginPath();
        if (o.forma === "circulo") c.arc(l / 2, a / 2, raio, 0, 7);
        else {
          const giro = p * o.torcao / 40;
          for (let k = 0; k <= 4; k++) c.lineTo(l / 2 + Math.cos(giro + k * 1.5708) * raio, a / 2 + Math.sin(giro + k * 1.5708) * raio);
        }
        c.stroke();
      }
    },
  };

  // a areia sem velocidade ou sem movimento não muda: não precisa ser redesenhada
  const parada = (tema, o) => tema === "molhada" && !(o.velocidade && o.movimento);
  let versao = 0;

  // cria um canvas que anima sozinho; `pausado()` diz quando parar de gastar processador
  function criar(tema, pausado) {
    const tela = document.createElement("canvas");
    const c = tela.getContext("2d");
    let ultimo = 0, tempo = 20;
    function quadro(agora) {
      if (ultimo && !tela.isConnected) return;  // saiu da cena: o laço termina
      requestAnimationFrame(quadro);
      if (ultimo && agora - ultimo < 40) return;  // ~25 quadros por segundo bastam
      const l = Math.round(tela.clientWidth * devicePixelRatio), a = Math.round(tela.clientHeight * devicePixelRatio);
      if (!l || !a) return;
      const mudou = tela.width !== l || tela.height !== a;
      const o = completas(tema, tela.opcoes), parado = parada(tema, o);
      if (ultimo && (pausado() || parado) && !mudou && !tela.dataset.sujo) return;
      if (parado) tela.dataset.parado = "1";  // quem usa o desenho como textura só o relê quando muda
      else delete tela.dataset.parado;
      if (ultimo && !pausado()) tempo += Math.min(agora - ultimo, 100) / 1000 * (+tela.dataset.velocidade || 1) * o.velocidade / 100;
      delete tela.dataset.sujo;
      ultimo = agora;
      if (mudou) { tela.width = l; tela.height = a; }
      TEMAS[tema](c, l, a, tempo, o);
      tela.dataset.versao = ++versao;  // quem usa o desenho como textura sabe que ele mudou
    }
    requestAnimationFrame(quadro);
    return tela;
  }

  // um quadro só, para miniaturas
  const desenhar = (tema, tela, opcoes, t = 20) => TEMAS[tema] && TEMAS[tema](tela.getContext("2d"), tela.width, tela.height, t, completas(tema, opcoes));

  return {criar, desenhar, temas: Object.keys(TEMAS), opcoes: tema => OPCOES[tema] || [], completas};
})();
