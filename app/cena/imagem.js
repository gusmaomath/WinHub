// Efeitos que mexem na própria imagem do fundo (água, tremor, desfoque, luz...), desenhados em WebGL.
// Cada camada é uma passada; a saída de uma é a entrada da próxima. "Área" diz onde a camada vale.
"use strict";
const Imagem = (() => {
  // p: posição na imagem (0 a 1, de cima para baixo); k: força já multiplicada pela área
  const COMUM = `precision mediump float;
varying vec2 v;
uniform sampler2D u;
uniform float t, forca, s, ang, raio, suave, prop, escuro, altura;
uniform vec3 cor;
uniform vec2 centro;
uniform int area;
uniform vec2 res;
uniform float grao;
vec4 tex(vec2 p) {
  vec2 q = vec2(p.x, 1. - p.y);
  // fundo granulado (os desenhados pelo programa): misturar pontos vizinhos apagaria o grão, então cada ponto
  // lê um ponto inteiro, sorteado conforme a distância (sem faixas, porque o sorteio é de cada um)
  if (grao > 0.) q = (floor(q * res - .5 + fract(sin(vec2(dot(gl_FragCoord.xy, vec2(12.9898, 78.233)),
    dot(gl_FragCoord.xy, vec2(39.346, 11.135)))) * 43758.5453)) + .5) / res;
  return texture2D(u, q);
}
float acaso(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ruido(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(mix(acaso(i), acaso(i + vec2(1, 0)), f.x), mix(acaso(i + vec2(0, 1)), acaso(i + 1.), f.x), f.y);
}
float mascara(vec2 p) {
  float d = max(suave * .5, .001);
  if (area == 1) return smoothstep(centro.y - d, centro.y + d, p.y);
  if (area == 2) return 1. - smoothstep(centro.y - d, centro.y + d, p.y);
  if (area == 3) return 1. - smoothstep(raio - d, raio + d, length((p - centro) * vec2(prop, 1.)));
  return 1.;
}
`;
  // parado: o resultado não muda com o tempo (com imagem, é desenhado uma vez só)
  const EFEITOS = {
    ondulacao: {glsl: `
  vec2 q = p * vec2(prop * 3., 11.) / s, d = vec2(cos(ang), sin(ang)) * t * .35;
  float e = .08;
  mat2 gira = mat2(.91, .41, -.41, .91);
  #define H(x) (ruido((x) + d + t * .25) + .5 * ruido(gira * (x) * 1.7 - d * .7 - t * .31))
  vec2 n = vec2(H(q + vec2(e, 0)) - H(q - vec2(e, 0)), H(q + vec2(0, e)) - H(q - vec2(0, e))) / (2. * e);
  vec4 c = tex(p + n * vec2(.004, .009) * k);
  c.rgb += cor * pow(clamp(dot(n, vec2(-.6, -.8)), 0., 1.), 4.) * (c.rgb * .8 + .015) * k;  // o reflexo acompanha o que há embaixo
  return c;`},
    ondas: {glsl: `
  vec2 d = vec2(cos(ang), sin(ang));
  float fase = dot(p * vec2(prop, 1.), d) * 26. / s - t * 2.2;
  return tex(p + vec2(-d.y, d.x) * sin(fase) * .014 * k);`},
    balanco: {glsl: `
  float onda = sin(t * 1.6 + ruido(p * 5. / s) * 6.283) + .4 * sin(t * 3.1 + p.x * 17. / s);
  return tex(p + vec2(onda * .008, onda * .002) * k);`},
    tremor: {glsl: `
  vec2 d = vec2(ruido(vec2(t * 2.3, 1.)), ruido(vec2(7., t * 2.9))) - .5;
  float z = 1. + .05 * k;
  return tex((p - .5) / z + .5 + d * .045 * k);`},
    redemoinho: {glsl: `
  vec2 q = (p - centro) * vec2(prop, 1.);
  float r = length(q), a = k * 3.5 * pow(max(0., 1. - r / max(raio, .01)), 2.) * (1. + .25 * sin(t));
  q = mat2(cos(a), sin(a), -sin(a), cos(a)) * q;
  return tex(centro + q / vec2(prop, 1.));`},
    lente: {parado: true, glsl: `
  vec2 q = (p - centro) * vec2(prop, 1.);
  float r = length(q) / max(raio, .01);
  if (r < 1.) q *= mix(1., mix(.45, 1., r * r), k);
  return tex(centro + q / vec2(prop, 1.));`},
    cromatica: {parado: true, glsl: `
  vec2 d = vec2(cos(ang), sin(ang)) * .012 * k * (.3 + length(p - .5));
  vec4 c = tex(p);
  return vec4(tex(p + d).r, c.g, tex(p - d).b, c.a);`},
    desfoque: {parado: true, glsl: `
  vec4 c = vec4(0.);
  for (int i = 0; i < 32; i++) {
    float r = sqrt((float(i) + .5) / 32.), a = float(i) * 2.39996;
    c += tex(p + vec2(cos(a) / prop, sin(a)) * r * .022 * k * s);
  }
  return c / 32.;`},
    zoom_borrado: {parado: true, glsl: `
  vec4 c = vec4(0.);
  for (int i = 0; i < 24; i++) c += tex(centro + (p - centro) * (1. - .12 * k * float(i) / 24.));
  return c / 24.;`},
    resplendor: {parado: true, glsl: `
  vec3 soma = vec3(0.);
  for (int i = 0; i < 32; i++) {
    float r = sqrt((float(i) + .5) / 32.), a = float(i) * 2.39996;
    soma += max(tex(p + vec2(cos(a) / prop, sin(a)) * r * .05 * s).rgb - .55, 0.);
  }
  vec4 c = tex(p);
  c.rgb += soma / 32. * cor * 5. * k;
  return c;`},
    causticas: {glsl: `
  vec2 q = p * vec2(prop, 1.) * 8. / s;
  q += vec2(ruido(q + t * .4), ruido(q - t * .3)) * 1.6;
  float a = abs(ruido(q + t * .5) - ruido(q * 1.3 - t * .45));
  vec4 c = tex(p + vec2(ruido(q), ruido(q + 9.)) * .006 * k);
  c.rgb += cor * pow(1. - a, 14.) * .6 * k;
  return c;`},
    brilho_passa: {glsl: `
  vec4 c = tex(p);
  float x = dot((p - .5) * vec2(prop, 1.), vec2(cos(ang), sin(ang))) + .5;
  float faixa = fract(t * .18) * 3. - 1.;
  c.rgb += cor * exp(-pow((x - faixa) / (.09 * s), 2.)) * k * (.25 + c.rgb);
  return c;`},
    cintilar: {glsl: `
  vec4 c = tex(p);
  vec2 g = p * vec2(prop, 1.) * 140. / s, i = floor(g);
  float n = acaso(i), pisca = pow(max(0., sin(t * (1. + 2. * acaso(i + 3.)) + n * 6.283)), 12.);
  float ponto = smoothstep(.5, .1, length(fract(g) - .5));
  c.rgb += cor * step(.93, n) * pisca * ponto * k * 1.6 * (.3 + dot(c.rgb, vec3(.6)));
  return c;`},
    // luz localizada: fora do alcance a imagem fica como era; a altura define o quanto o relevo aparece
    iluminacao: {parado: true, glsl: `
  vec4 c = tex(p);
  vec2 q = (centro - p) * vec2(prop, 1.);
  float luz = 1. - smoothstep(1. - max(suave, .02), 1., length(q) / max(raio, .01));
  vec2 e = vec2(.0018 / prop, .0018);
  vec3 cinza = vec3(.299, .587, .114);
  float gx = dot(tex(p + vec2(e.x, 0.)).rgb - tex(p - vec2(e.x, 0.)).rgb, cinza);
  float gy = dot(tex(p + vec2(0., e.y)).rgb - tex(p - vec2(0., e.y)).rgb, cinza);
  vec3 n = normalize(vec3(-gx * 7., -gy * 7., 1.));
  vec3 l = normalize(vec3(q, .04 + altura * raio * 1.6));
  float relevo = clamp(dot(n, l) / max(l.z, .08), 0., 2.5);  // superfície lisa vale 1
  c.rgb = c.rgb * (1. - escuro * (1. - luz)) + cor * luz * relevo * forca * (.1 + c.rgb * 1.6);
  return c;`, semArea: true},
    matiz: {parado: true, glsl: `
  vec4 c = tex(p);
  float cinza = dot(c.rgb, vec3(.299, .587, .114));
  c.rgb = mix(c.rgb, clamp(cor * cinza * 1.8, 0., 1.), k);
  return c;`},
    pulso: {glsl: `
  vec4 c = tex(p);
  float onda = .5 + .5 * sin(t * 2.4);
  c.rgb *= 1. + (cor * 1.4 - .4) * onda * k * .6;
  return c;`},
    vhs: {glsl: `
  float linha = floor(p.y * 240.);
  float salto = step(.992, acaso(vec2(floor(t * 9.), floor(p.y * 30.))));
  vec2 q = p + vec2((acaso(vec2(linha, floor(t * 24.))) - .5) * .004 + salto * .03, 0.) * k;
  float d = .004 * k;
  vec4 c = vec4(tex(q + vec2(d, 0.)).r, tex(q).g, tex(q - vec2(d, 0.)).b, tex(q).a);
  c.rgb *= 1. - .18 * k * step(.5, fract(p.y * 180.));
  c.rgb += (acaso(p * 900. + fract(t)) - .5) * .12 * k;
  return c;`},
  };

  const VERTICE = "attribute vec2 a; varying vec2 v; void main() { v = a * .5 + .5; gl_Position = vec4(a, 0., 1.); }";
  const AREAS = {tudo: 0, base: 1, topo: 2, circulo: 3};
  const tela = document.createElement("canvas");
  tela.className = "distorcao";
  let gl = null, falhou = false, entrada, alvos = [], tamanho = "", programas = {};
  let lista = [], caixa = null, pausado = () => false, girando = false, sujo = true, ultimo = 0, assinatura = "", quadros = 0;
  const tempos = new Map();

  function textura() {
    const x = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, x);
    for (const [nome, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                             [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, nome, v);
    return x;
  }
  function sombreador(tipo, fonte) {
    const s = gl.createShader(tipo);
    gl.shaderSource(s, fonte);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function programa(tipo) {
    if (programas[tipo]) return programas[tipo];
    const e = EFEITOS[tipo], p = gl.createProgram();
    const principal = `vec4 efeito(vec2 p, float k) {${e.glsl}\n}\nvoid main() { vec2 p = vec2(v.x, 1. - v.y); ` +
      `gl_FragColor = efeito(p, forca * ${e.semArea ? "1." : "mascara(p)"}); }`;
    gl.attachShader(p, sombreador(gl.VERTEX_SHADER, VERTICE));
    gl.attachShader(p, sombreador(gl.FRAGMENT_SHADER, COMUM + principal));
    gl.bindAttribLocation(p, 0, "a");
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    for (const n of ["t", "forca", "s", "ang", "raio", "suave", "prop", "cor", "centro", "area", "escuro", "altura", "res", "grao"]) u[n] = gl.getUniformLocation(p, n);
    return programas[tipo] = {p, u};
  }
  function iniciar() {
    gl = tela.getContext("webgl", {premultipliedAlpha: false, preserveDrawingBuffer: true});
    if (!gl) throw new Error("sem WebGL");
    programas = {};
    tamanho = "";
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    entrada = textura();
  }
  function preparar(l, a) {
    if (tamanho === l + "x" + a) return;
    tamanho = l + "x" + a;
    tela.width = l;
    tela.height = a;
    alvos.forEach(x => { gl.deleteTexture(x.cor); gl.deleteFramebuffer(x.quadro); });
    alvos = [0, 1].map(() => {
      const cor = textura(), quadro = gl.createFramebuffer();
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, l, a, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.bindFramebuffer(gl.FRAMEBUFFER, quadro);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, cor, 0);
      return {cor, quadro};
    });
    sujo = true;
  }

  // a imagem, o vídeo ou o desenho que está no fundo, se já tiver o que mostrar
  function fonte() {
    const m = caixa && caixa.firstElementChild;
    if (!m || m === tela) return null;
    const [l, a] = m.tagName === "VIDEO" ? (m.readyState >= 2 ? [m.videoWidth, m.videoHeight] : [0, 0])
      : m.tagName === "IMG" ? (m.complete && !/\.gif($|\?)/i.test(m.src) ? [m.naturalWidth, m.naturalHeight] : [0, 0])
      : m.tagName === "CANVAS" ? [m.width, m.height] : [0, 0];
    return l && a ? {m, l, a} : null;
  }

  const movel = m => m.tagName === "VIDEO" || (m.tagName === "CANVAS" && !m.dataset.parado);
  const marca = f => [f.l, f.a, f.m.currentSrc || f.m.src || "", f.m.dataset.versao, f.m.style.cssText, innerWidth, innerHeight].join();

  function pintar() {
    const f = fonte();
    if (!f) { tela.style.display = "none"; return; }
    // tantos pontos quantos aparecem na tela (encaixe e zoom), sem passar do original
    const zoom = +(/scale\(([\d.]+)\)/.exec(f.m.style.transform)?.[1] || 1);
    const cheio = Math.max((f.m.clientWidth || f.l) / f.l, (f.m.clientHeight || f.a) / f.a) * zoom * devicePixelRatio;
    const reduz = Math.min(1, cheio, 3840 / Math.max(f.l, f.a)), l = Math.max(1, Math.round(f.l * reduz)), a = Math.max(1, Math.round(f.a * reduz));
    preparar(l, a);
    // mesmo encaixe, enquadramento e filtros do fundo original
    const css = f.m.style.cssText;
    if (tela.style.cssText !== css) tela.style.cssText = css;
    const chave = l + "x" + a + marca(f);
    if (movel(f.m) || sujo || chave !== assinatura) {
      gl.bindTexture(gl.TEXTURE_2D, entrada);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, f.m);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      assinatura = chave;
    }
    gl.viewport(0, 0, l, a);
    let origem = entrada;
    lista.forEach((e, n) => {
      const {p, u} = programa(e.tipo), fim = n === lista.length - 1, alvo = alvos[n % 2];
      gl.bindFramebuffer(gl.FRAMEBUFFER, fim ? null : alvo.quadro);
      gl.useProgram(p);
      gl.bindTexture(gl.TEXTURE_2D, origem);
      gl.uniform1f(u.t, tempos.get(e.id) || 0);
      gl.uniform1f(u.forca, (e.forca ?? 50) / 100);
      gl.uniform1f(u.s, (e.escala || 100) / 100);
      gl.uniform1f(u.ang, (e.angulo || 0) * Math.PI / 180);
      gl.uniform1f(u.raio, (e.raio ?? 40) / 100);
      gl.uniform1f(u.suave, (e.suave ?? 30) / 100);
      gl.uniform1f(u.prop, l / a);
      gl.uniform1f(u.escuro, (e.escuro ?? 0) / 100);
      gl.uniform1f(u.altura, (e.altura ?? 40) / 100);
      gl.uniform3fv(u.cor, [1, 3, 5].map(i => parseInt((e.cor || "#ffffff").slice(i, i + 2), 16) / 255));
      gl.uniform2f(u.centro, (e.ax ?? 50) / 100, (e.ay ?? 50) / 100);
      gl.uniform1i(u.area, AREAS[e.area] || 0);
      gl.uniform2f(u.res, l, a);
      gl.uniform1f(u.grao, f.m.tagName === "CANVAS" ? 1 : 0);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      origem = alvo.cor;
    });
    tela.style.display = "";
    sujo = false;
    tela.dataset.quadros = ++quadros;
  }

  function quadro(agora) {
    if (!lista.length || falhou) { girando = false; return; }
    requestAnimationFrame(quadro);
    if (agora - ultimo < 33) return;
    const passou = Math.min(agora - ultimo, 100) / 1000;
    ultimo = agora;
    const f = fonte();
    const vivo = f && (movel(f.m) || lista.some(e => !EFEITOS[e.tipo].parado));
    const mudou = f && !assinatura.endsWith(marca(f));
    if (!sujo && !mudou && (pausado() || !vivo)) return;
    // o tempo volta de hora em hora: números grandes perdem precisão na placa de vídeo
    if (!pausado()) for (const e of lista) tempos.set(e.id, ((tempos.get(e.id) ?? 20) + passou * (e.velocidade ?? 100) / 100) % 3600);
    try {
      pintar();
    } catch (erro) {  // sem placa de vídeo que dê conta: fica o fundo como era
      console.error(erro);
      falhou = true;
      tela.style.display = "none";
    }
  }

  function definir(fundo, camadas, estaPausado) {
    caixa = fundo;
    pausado = estaPausado;
    lista = camadas.filter(e => e.ligado && EFEITOS[e.tipo]);
    sujo = true;
    if (!lista.length || falhou || !caixa.firstElementChild) { tela.remove(); return; }
    try {
      if (!gl) iniciar();
    } catch (erro) { console.error(erro); falhou = true; return; }
    if (tela.parentElement !== caixa) caixa.append(tela);
    if (!girando) { girando = true; requestAnimationFrame(quadro); }
  }
  tela.addEventListener("webglcontextlost", ev => { ev.preventDefault(); tela.style.display = "none"; });
  tela.addEventListener("webglcontextrestored", () => { gl = null; iniciar(); sujo = true; });

  return {definir, tipos: Object.keys(EFEITOS)};
})();
