// Fundo de um widget: nenhum, vidro líquido, fosco, escuro, claro, sólido, gradiente, contorno ou cápsula de cor.
// A área de trabalho e as miniaturas do programa usam este mesmo desenho.
"use strict";
const Molduras = (() => {
  const TIPOS = [["nenhum", "Sem fundo"], ["vidro", "Vidro líquido"], ["cristal", "Cristal"], ["fosco", "Fosco"],
    ["escuro", "Escuro"], ["claro", "Claro"], ["solido", "Sólido"], ["gradiente", "Gradiente"], ["contorno", "Contorno"],
    ["neon", "Neon"], ["linha", "Régua"]];
  const BASE = {cor: "#ffffff", cor2: "#00a799", forca: 10, raio: 26, folga: 50, borda: 60, sombra: 45, desfoque: 6,
    refracao: 45};
  const PADROES = {
    nenhum: {}, vidro: {forca: 6, desfoque: 3, borda: 80}, cristal: {forca: 2, desfoque: 1.5, borda: 100, refracao: 38, sombra: 25},
    fosco: {forca: 14, desfoque: 22, borda: 35, refracao: 0}, escuro: {cor: "#070a1c", forca: 62, desfoque: 18, borda: 25},
    claro: {cor: "#f7f5ef", forca: 82, desfoque: 18, borda: 40}, solido: {cor: "#111633", forca: 100, borda: 30},
    gradiente: {cor: "#00a799", cor2: "#ff5b35", forca: 75, borda: 45}, contorno: {forca: 0, borda: 70, sombra: 0},
    neon: {cor: "#070a1c", cor2: "#00a799", forca: 40, borda: 90, sombra: 60}, linha: {cor2: "#00a799", forca: 0, borda: 70, sombra: 0},
  };

  const novo = tipo => ({tipo, ...BASE, ...PADROES[tipo]});

  // widgets antigos guardavam "vidro" ou "cartao"
  function de(e) {
    if (e.moldura) return e.moldura;
    if (e.vidro) return {...novo("vidro"), cor: e.vidro.cor, forca: e.vidro.tinta, raio: e.vidro.raio / 2,
      desfoque: e.vidro.desfoque, refracao: e.vidro.refracao, borda: e.vidro.brilho, folga: 30};
    return e.cartao ? {...novo("escuro"), folga: 30} : novo("nenhum");
  }

  const rgb = cor => [1, 3, 5].map(i => parseInt((cor || "#ffffff").slice(i, i + 2), 16)).join();

  function aplicar(caixa, m) {
    for (const [tipo] of TIPOS) caixa.classList.remove("m-" + tipo);
    caixa.classList.add("moldura-w", "m-" + m.tipo);
    const s = caixa.style;
    s.setProperty("--m-cor", rgb(m.cor));
    s.setProperty("--m-cor2", rgb(m.cor2));
    s.setProperty("--m-forca", m.forca / 100);
    s.setProperty("--m-borda", m.borda / 100);
    s.setProperty("--m-sombra", m.sombra / 100);
    s.setProperty("--m-raio", m.raio / 30 + "em");
    s.setProperty("--m-folga", m.tipo === "nenhum" ? ".35em" : .35 + m.folga / 70 + "em");
  }

  // o desfoque e a lente dependem do tamanho final do widget; chamar depois de ele estar na página
  function lente(caixa, id, m) {
    const semFundo = ["nenhum", "solido", "linha", "contorno"].includes(m.tipo);
    const l = caixa.offsetWidth, a = caixa.offsetHeight;
    if (semFundo || !l || !a) { caixa.style.backdropFilter = ""; return; }
    const raio = parseFloat(getComputedStyle(caixa).borderTopLeftRadius) || 0, borda = Math.max(8, Math.min(l, a) * .22);
    const desvio = m.refracao && typeof Vidro !== "undefined"
      ? Vidro.filtro(id, l, a, raio, borda, m.refracao / 100 * borda * 2.2) + " " : "";
    caixa.style.backdropFilter =
      `${desvio}blur(${m.desfoque * Math.min(innerWidth, innerHeight) / 1080}px) saturate(1.8) brightness(1.06)`;
  }

  return {TIPOS, novo, de, aplicar, lente};
})();
