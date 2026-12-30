// Partes do relógio e como cada uma vira texto. Usado pela cena e pelas miniaturas do programa.
"use strict";

function partesDe(e) {
  if (e.partes) return e.partes;
  // widgets criados antes das partes
  const hora = {tipo: "hora", formato: (e.formato12 ? "12" : "24") + (e.segundos ? "s" : ""), tamanho: 1};
  return e.data === false ? [hora] : [hora, {tipo: "dia", formato: "longo", tamanho: .3},
                                      {tipo: "data", formato: "extenso", tamanho: .3}];
}

function textoDaParte(p, idioma, agora) {
  const data = o => agora.toLocaleDateString(idioma, o);
  let t = "";
  if (p.tipo === "hora") {
    const doze = (p.formato || "24").startsWith("12");
    t = agora.toLocaleTimeString(idioma, {hour: "2-digit", minute: "2-digit",
      second: (p.formato || "").endsWith("s") ? "2-digit" : undefined, hourCycle: doze ? "h12" : "h23"});
  } else if (p.tipo === "dia") {
    t = data({weekday: p.formato === "curto" ? "short" : "long"}).replace(/\.$/, "");
    if (p.formato === "simples") t = t.replace(/-feira$/, "");
  } else if (p.formato === "ponto") {
    t = `${agora.getDate()} ${data({month: "long"})}, ${agora.getFullYear()}`;
  } else {
    t = data({extenso: {day: "numeric", month: "long"}, longa: {day: "numeric", month: "long", year: "numeric"},
              media: {day: "2-digit", month: "short"}, numerica: {day: "2-digit", month: "2-digit", year: "numeric"},
              curta: {day: "2-digit", month: "2-digit"}}[p.formato] || {day: "numeric", month: "long"});
  }
  if (p.acentos === false) t = t.normalize("NFD").replace(/\p{M}/gu, "");
  if (p.caixa === "alta") t = t.toLocaleUpperCase(idioma);
  if (p.caixa === "baixa") t = t.toLocaleLowerCase(idioma);
  return (p.antes || "") + t + (p.depois || "");
}
