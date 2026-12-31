// Camadas de efeito sobre (ou sob) os widgets: chuva, neve, poeira, vaga-lumes, neblina, luz, vinheta, brasas, folhas, fumaça, relâmpago, raios de luz e granulado.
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
    brasas(c, l, a, t, e, m) {
      const r = sorteio(97), n = e.quantidade * 3;
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < n; i++) {
        const fundo = .3 + r() * .7, fase = r() * 6.28;
        const sobe = volta(r() + t * .06 * fundo, 1), y = a * (1.05 - sobe * 1.1);
        const x = volta(r() * l + Math.sin(t * 1.3 + fase) * 22 * m + (a - y) * Math.tan(e.angulo * Math.PI / 180), l);
        nuvem(c, x, y, 9 * fundo * e.tamanho / 100 * m, e.cor, e.opacidade / 100 * (1 - sobe) * (.6 + .4 * Math.sin(t * 6 + fase)));
      }
      c.globalCompositeOperation = "source-over";
    },
    folhas(c, l, a, t, e, m) {
      const r = sorteio(101), n = Math.ceil(e.quantidade * .9);
      c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const fundo = .4 + r() * .6, fase = r() * 6.28;
        const y = volta(r() * a + t * 90 * fundo * m, a + 60) - 30;
        const x = volta(r() * l + Math.sin(t * .9 + fase) * 60 * m + y * Math.tan(e.angulo * Math.PI / 180), l);
        const s = 13 * fundo * e.tamanho / 100 * m;
        c.save();
        c.translate(x, y);
        c.rotate(t * (.6 + fundo) + fase);
        c.scale(1, .35 + .65 * Math.abs(Math.sin(t * 1.7 + fase)));
        c.globalAlpha = e.opacidade / 100 * fundo;
        c.beginPath();
        c.moveTo(-s, 0);
        c.quadraticCurveTo(0, -s * .8, s, 0);
        c.quadraticCurveTo(0, s * .8, -s, 0);
        c.fill();
        c.restore();
      }
    },
    fumaca(c, l, a, t, e) {
      const r = sorteio(107), n = 4 + Math.round(e.quantidade / 6);
      for (let i = 0; i < n; i++) {
        const sobe = volta(r() + t * (.015 + r() * .02), 1), base = r() * l;
        const raio = Math.max(l, a) * (.05 + sobe * .14) * e.tamanho / 100;
        const x = base + Math.sin(t * .4 + i) * raio * .4 + sobe * a * Math.tan(e.angulo * Math.PI / 180);
        nuvem(c, x, a * (1.1 - sobe), raio, e.cor, e.opacidade / 100 * .3 * Math.sin(sobe * Math.PI));
      }
    },
    relampago(c, l, a, t, e, m) {
      const ciclo = 9 - e.quantidade * .07, k = Math.floor(t / ciclo), dentro = t / ciclo - k;
      const clarao = dentro * ciclo;  // segundos desde o começo do ciclo
      if (clarao > .55) return;
      const forca = e.opacidade / 100 * Math.max(0, 1 - clarao * 1.8) * (clarao > .12 && clarao < .2 ? .2 : 1);
      const r = sorteio(113 + (k % 997) * 31);
      r();
      let x = l * (.1 + r() * .8), y = 0;
      c.globalAlpha = forca * .35;
      c.fillStyle = e.cor;
      c.fillRect(0, 0, l, a);
      c.globalAlpha = forca;
      c.strokeStyle = e.cor;
      c.lineWidth = 2.6 * e.tamanho / 100 * m;
      c.beginPath();
      c.moveTo(x, y);
      while (y < a * .75) {
        x += (r() - .5) * 90 * m + Math.tan(e.angulo * Math.PI / 180) * 20 * m;
        y += (20 + r() * 50) * m;
        c.lineTo(x, y);
      }
      c.stroke();
    },
    raios(c, l, a, t, e) {
      const r = sorteio(127), n = 3 + Math.round(e.quantidade / 10), comprido = Math.hypot(l, a) * 1.2;
      const x0 = l * (.5 - e.angulo / 60), y0 = -a * .15;
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < n; i++) {
        const meio = Math.PI / 2 + (r() - .5) * 1.3 + Math.sin(t * .15 + i) * .06, abre = (.02 + r() * .05) * e.tamanho / 100;
        const g = c.createRadialGradient(x0, y0, 0, x0, y0, comprido);
        g.addColorStop(0, rgba(e.cor, e.opacidade / 100 * .4 * (.5 + .5 * Math.sin(t * (.3 + r() * .4) + i * 2))));
        g.addColorStop(1, rgba(e.cor, 0));
        c.fillStyle = g;
        c.beginPath();
        c.moveTo(x0, y0);
        c.arc(x0, y0, comprido, meio - abre, meio + abre);
        c.fill();
      }
      c.globalCompositeOperation = "source-over";
    },
    estrelas(c, l, a, t, e, m) {
      const r = sorteio(139), n = e.quantidade * 4;
      c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const x = r() * l, y = r() * a, fase = r() * 6.28, ritmo = .6 + r() * 2;
        const brilho = Math.pow(Math.max(0, Math.sin(t * ritmo + fase)), 3), s = (1 + r() * 2.2) * e.tamanho / 100 * m;
        c.globalAlpha = e.opacidade / 100 * brilho;
        c.fillRect(x - s / 2, y - s / 2, s, s);
        if (i % 9 === 0) {  // algumas fazem uma cruz de luz
          c.fillRect(x - s * 3, y - s * .15, s * 6, s * .3);
          c.fillRect(x - s * .15, y - s * 3, s * .3, s * 6);
        }
      }
    },
    respingos(c, l, a, t, e, m) {
      const r = sorteio(149), n = e.quantidade * 2, gira = (e.angulo || 0) * Math.PI / 180;
      c.strokeStyle = c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const periodo = .7 + r() * .9, ciclo = t / periodo + r(), k = Math.floor(ciclo), p = ciclo - k;
        const q = sorteio(1 + (k % 997) * 131 + i);
        q();
        const x = q() * l, y = a * (.45 + q() * .55), perto = .35 + (y / a - .45) * 1.2;
        const raio = (4 + p * 26) * perto * e.tamanho / 100 * m;
        c.globalAlpha = e.opacidade / 100 * (1 - p) * perto;
        c.lineWidth = Math.max(.6, 1.6 * m * perto);
        c.beginPath();
        c.ellipse(x, y, raio, raio * .32, gira, 0, 6.29);
        c.stroke();
        if (p < .35) for (let g = 0, gotas = 2 + Math.floor(q() * 3); g < gotas; g++) {  // as gotas que saltam
          const lado = (q() - .5) * 2.2, alto = (10 + q() * 22) * perto * m, s = (.5 + q()) * perto * e.tamanho / 100 * m;
          c.beginPath();
          const salto = Math.sin(p / .35 * Math.PI) * alto;
          c.arc(x + lado * raio + salto * Math.sin(gira), y - salto * Math.cos(gira), s, 0, 6.29);
          c.fill();
        }
      }
    },
    bolhas(c, l, a, t, e, m) {
      const r = sorteio(151), n = Math.ceil(e.quantidade * .8);
      c.strokeStyle = c.fillStyle = e.cor;
      for (let i = 0; i < n; i++) {
        const fundo = .35 + r() * .65, fase = r() * 6.28, raio = 18 * fundo * e.tamanho / 100 * m;
        const y = a + raio - volta(r() * a + t * 55 * fundo * m, a + raio * 2);
        const x = volta(r() * l + Math.sin(t * .9 + fase) * 18 * m + (a - y) * Math.tan((e.angulo || 0) * Math.PI / 180), l);
        c.globalAlpha = e.opacidade / 100 * fundo;
        c.lineWidth = Math.max(.6, 1.4 * m);
        c.beginPath();
        c.arc(x, y, raio, 0, 6.29);
        c.stroke();
        c.beginPath();
        c.arc(x - raio * .35, y - raio * .35, raio * .18, 0, 6.29);
        c.fill();
      }
    },
    faiscas(c, l, a, t, e, m) {
      const r = sorteio(157), n = e.quantidade * 2;
      c.strokeStyle = e.cor;
      c.lineCap = "round";
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < n; i++) {
        const ciclo = t * (.7 + r() * .9) + r(), k = Math.floor(ciclo), p = ciclo - k;
        const q = sorteio(3 + (k % 997) * 173 + i);
        q();
        const dir = -Math.PI / 2 + (q() - .5) * 2.4 + e.angulo * Math.PI / 180, v = (220 + q() * 420) * m;
        const x0 = l * (.5 + (q() - .5) * .08), y0 = a * .82;
        const ponto = s => [x0 + Math.cos(dir) * v * s, y0 + Math.sin(dir) * v * s + 420 * m * s * s];
        c.globalAlpha = e.opacidade / 100 * (1 - p);
        c.lineWidth = 2 * e.tamanho / 100 * m;
        c.beginPath();
        c.moveTo(...ponto(Math.max(0, p - .05)));
        c.lineTo(...ponto(p));
        c.stroke();
      }
      c.globalCompositeOperation = "source-over";
    },
    granulado(c, l, a, t, e, m) {
      const r = sorteio(131 + Math.floor(t * 24) % 8), n = Math.round(l * a / 900 * e.quantidade / 50);
      c.fillStyle = e.cor;
      c.globalAlpha = e.opacidade / 100 * .6;
      const s = Math.max(1, 1.8 * e.tamanho / 100 * m);
      for (let i = 0; i < n; i++) c.fillRect(r() * l, r() * a, s, s);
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
