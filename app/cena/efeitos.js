// Camadas de efeito sobre (ou sob) os widgets: chuva, neve, poeira, vaga-lumes, neblina, luz e vinheta.
"use strict";
const Efeitos = (() => {
  const rgba = (cor, a) => `rgba(${[1, 3, 5].map(i => parseInt((cor || "#ffffff").slice(i, i + 2), 16)).join()},${a})`;
  function sorteio(semente) {
    return () => (semente = (semente * 16807) % 2147483647) / 2147483647;
  }
  const volta = (v, max) => ((v % max) + max) % max;

  function nuvem(c, x, y, r, cor, a) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, rgba(cor, a));
    g.addColorStop(1, rgba(cor, 0));
    c.fillStyle = g;
    c.fillRect(x - r, y - r, r * 2, r * 2);
  }

  const DESENHOS = {
    chuva(c, l, a, t, e, m) {
      const r = sorteio(31), n = e.quantidade * 9, inclina = Math.tan(e.angulo * Math.PI / 180);
      c.strokeStyle = e.cor;
      c.lineCap = "round";
      for (let i = 0; i < n; i++) {
        const fundo = .35 + r() * .65;  // gotas distantes são menores e mais lentas
        const y = volta(r() * a + t * 900 * fundo * m, a + 80) - 40;
        const x = volta(r() * l * 1.4 - l * .2 + y * inclina, l);
        const tam = 22 * fundo * e.tamanho / 100 * m;
        c.globalAlpha = e.opacidade / 100 * fundo;
        c.lineWidth = 1.6 * fundo * m * Math.sqrt(e.tamanho / 100);
        c.beginPath();
        c.moveTo(x, y);
        c.lineTo(x + tam * inclina, y + tam);
        c.stroke();
      }
    },
    neve(c, l, a, t, e, m) {
      const r = sorteio(47), n = e.quantidade * 5;
      c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const fundo = .3 + r() * .7, fase = r() * 6.28;
        const y = volta(r() * a + t * 70 * fundo * m, a + 20) - 10;
        const x = volta(r() * l + Math.sin(t * .8 + fase) * 30 * m + y * Math.tan(e.angulo * Math.PI / 180), l);
        c.globalAlpha = e.opacidade / 100 * fundo;
        c.beginPath();
        c.arc(x, y, 3.4 * fundo * e.tamanho / 100 * m, 0, 7);
        c.fill();
      }
    },
    poeira(c, l, a, t, e, m) {
      const r = sorteio(59), n = e.quantidade * 6;
      c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const fundo = .3 + r() * .7, fase = r() * 6.28;
        const x = volta(r() * l + t * 22 * fundo * m, l);
        const y = volta(r() * a - x * Math.tan(e.angulo * Math.PI / 180) + Math.sin(t * .5 + fase) * 14 * m, a);
        c.globalAlpha = e.opacidade / 100 * (.3 + .7 * Math.abs(Math.sin(t * .7 + fase))) * fundo;
        const s = 2.4 * fundo * e.tamanho / 100 * m;
        c.fillRect(x, y, s, s);
      }
    },
    vagalumes(c, l, a, t, e, m) {
      const r = sorteio(71), n = Math.ceil(e.quantidade * .7);
      for (let i = 0; i < n; i++) {
        const fase = r() * 6.28, raio = 14 * e.tamanho / 100 * m;
        const x = l * r() + Math.sin(t * (.15 + r() * .2) + fase) * l * .05;
        const y = a * r() + Math.cos(t * (.1 + r() * .2) + fase) * a * .05;
        nuvem(c, x, y, raio, e.cor, e.opacidade / 100 * Math.abs(Math.sin(t * .6 + fase)));
      }
    },
    neblina(c, l, a, t, e) {
      const r = sorteio(83), n = 3 + Math.round(e.quantidade / 8);
      for (let i = 0; i < n; i++) {
        const raio = Math.max(l, a) * (.16 + r() * .2) * e.tamanho / 100;
        const x = volta(r() * l + t * (6 + r() * 14), l + raio * 2) - raio;
        nuvem(c, x, a * (.55 + r() * .5), raio, e.cor, e.opacidade / 100 * .28);
      }
    },
    luz(c, l, a, t, e) {
      const raio = Math.max(l, a) * .55 * e.tamanho / 100;
      const x = l * (.5 + .4 * Math.cos(t * .12)), y = a * (.3 + .22 * Math.sin(t * .17));
      c.globalCompositeOperation = "lighter";
      nuvem(c, x, y, raio, e.cor, e.opacidade / 100 * (.35 + e.quantidade / 250));
      c.globalCompositeOperation = "source-over";
    },
    vinheta(c, l, a, t, e) {
      const g = c.createRadialGradient(l / 2, a / 2, Math.min(l, a) * .25 * e.tamanho / 100, l / 2, a / 2, Math.hypot(l, a) / 2);
      g.addColorStop(0, rgba(e.cor, 0));
      g.addColorStop(1, rgba(e.cor, e.opacidade / 100));
      c.fillStyle = g;
      c.fillRect(0, 0, l, a);
    },
  };

  const telas = new Map();  // o canvas -> {lista, tempo}
  let ultimo = 0, girando = false, pausado = () => false;

  function quadro(agora) {
    if (![...telas.values()].some(v => v.lista.length)) { girando = false; return; }
    requestAnimationFrame(quadro);
    if (agora - ultimo < 33) return;
    const passou = Math.min(agora - ultimo, 100) / 1000;
    ultimo = agora;
    for (const [tela, v] of telas) {
      if (!pausado()) v.tempo += passou;
      pintar(tela, v);
    }
  }
  function pintar(tela, v) {
    const l = tela.clientWidth, a = tela.clientHeight;
    if (!l || !a) return;
    if (tela.width !== l || tela.height !== a) { tela.width = l; tela.height = a; }
    const c = tela.getContext("2d"), m = Math.max(l, a) / 1920;
    c.clearRect(0, 0, l, a);
    for (const e of v.lista) {
      c.save();
      DESENHOS[e.tipo](c, l, a, v.tempo * e.velocidade / 100, e, m);
      c.restore();
    }
  }

  // desenha em `tela` as camadas ligadas da lista, na ordem dada
  function definir(tela, lista, estaPausado) {
    pausado = estaPausado;
    const v = telas.get(tela) || {tempo: 40};
    v.lista = lista.filter(e => e.ligado && DESENHOS[e.tipo]);
    telas.set(tela, v);
    if (!v.lista.length) tela.getContext("2d").clearRect(0, 0, tela.width, tela.height);
    else if (!girando) { girando = true; requestAnimationFrame(quadro); }
  }

  return {definir};
})();
