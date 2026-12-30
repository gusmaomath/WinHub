// "Liquid glass": o que está atrás é desfocado e entortado nas bordas, como numa lente.
// O navegador faz isso com um filtro SVG usado em backdrop-filter; o mapa de desvio é gerado aqui.
"use strict";
const Vidro = (() => {
  const SVG = "http://www.w3.org/2000/svg";
  const mapas = new Map(), filtros = new Map();
  let defs = null, n = 0;

  // vermelho = desvio horizontal, verde = vertical, 128 = sem desvio
  function mapa(l, a, raio, borda) {
    const chave = [l, a, raio, borda].join();
    if (mapas.has(chave)) return mapas.get(chave);
    const tela = document.createElement("canvas");
    tela.width = l; tela.height = a;
    const ctx = tela.getContext("2d"), img = ctx.createImageData(l, a), d = img.data;
    const mx = l / 2, my = a / 2, r = Math.min(raio, mx, my);
    for (let y = 0; y < a; y++) {
      for (let x = 0; x < l; x++) {
        const px = x + .5 - mx, py = y + .5 - my;
        const qx = Math.abs(px) - (mx - r), qy = Math.abs(py) - (my - r);
        // distância até a borda do retângulo arredondado (positiva por dentro) e direção para fora
        const dentro = r - Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) - Math.min(Math.max(qx, qy), 0);
        let nx = 0, ny = 0;
        if (qx > 0 && qy > 0) { const h = Math.hypot(qx, qy); nx = qx / h; ny = qy / h; }
        else if (qx > qy) nx = 1; else ny = 1;
        const t = Math.max(0, 1 - Math.max(dentro, 0) / borda), forca = t * t;
        const i = (y * l + x) * 4;
        d[i] = 128 - Math.sign(px) * nx * forca * 127;
        d[i + 1] = 128 - Math.sign(py) * ny * forca * 127;
        d[i + 2] = 128;
        d[i + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const url = tela.toDataURL();
    if (mapas.size > 40) mapas.clear();
    mapas.set(chave, url);
    return url;
  }

  function criar(tag, atributos, pai) {
    const e = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
    if (pai) pai.append(e);
    return e;
  }

  // cria (ou reaproveita) o filtro de um elemento identificado por `id` e devolve "url(#...)"
  function filtro(id, l, a, raio, borda, escala) {
    if (!defs) {
      const svg = criar("svg", {width: 0, height: 0, style: "position:absolute"}, document.body);
      defs = criar("defs", {}, svg);
    }
    l = Math.max(2, Math.round(l)); a = Math.max(2, Math.round(a));
    const chave = [l, a, Math.round(raio), Math.round(borda), Math.round(escala)].join();
    let f = filtros.get(id);
    if (f && f.chave === chave) return `url(#${f.no.id})`;
    if (f) f.no.remove();
    const no = criar("filter", {id: "lente" + (++n), x: 0, y: 0, width: l, height: a,
                                filterUnits: "userSpaceOnUse", "color-interpolation-filters": "sRGB"}, defs);
    criar("feImage", {x: 0, y: 0, width: l, height: a, preserveAspectRatio: "none", result: "mapa",
                      href: mapa(l, a, raio, Math.max(1, borda))}, no);
    criar("feDisplacementMap", {in: "SourceGraphic", in2: "mapa", scale: escala,
                                xChannelSelector: "R", yChannelSelector: "G"}, no);
    filtros.set(id, {chave, no});
    return `url(#${no.id})`;
  }

  return {filtro};
})();
