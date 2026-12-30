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

  const TEMAS = {
    areia(c, l, a, t) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, "#1d1a22"], [1, "#0b0a0e"]]);
      c.fillRect(0, 0, l, a);
      luz(c, l * .5, a * .45, Math.max(l, a) * .6, "rgba(92,72,128,.35)");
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
                              [[0, `hsl(265 14% ${17 - k * 1.3}%)`], [1, "#08070a"]]);
        c.fill();
      }
      const r = sorteio(7);
      c.fillStyle = "rgba(200,190,230,.5)";
      for (let i = 0; i < 260; i++) {
        const x = (r() * l + t * (4 + r() * 16)) % l, y = r() * a + Math.sin(t * .4 + i) * 6;
        const s = r() * 1.8 * Math.max(l, a) / 1920;
        c.fillRect(x, y, s, s);
      }
    },
    aurora(c, l, a, t) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, "#050b1d"], [1, "#0b1f2e"]]);
      c.fillRect(0, 0, l, a);
      c.globalCompositeOperation = "lighter";
      [[150, .30], [175, .42], [280, .36]].forEach(([tom, altura], k) => {
        for (let x = 0; x < l; x += 10) {
          const u = x / l;
          const y = a * (altura + Math.sin(u * 4 + t * .18 + k * 2) * .09 + Math.sin(u * 11 - t * .11 + k) * .035);
          const h = a * (.22 + .09 * Math.sin(u * 23 + t * .5 + k * 3));
          c.fillStyle = degrade(c, 0, y - h, 0, y + h * .25,
                                [[0, "transparent"], [.8, `hsla(${tom},85%,58%,.11)`], [1, "transparent"]]);
          c.fillRect(x, y - h, 11, h * 1.25);
        }
      });
      c.globalCompositeOperation = "source-over";
    },
    ondas(c, l, a, t) {
      c.fillStyle = degrade(c, 0, 0, l, a, [[0, "#141a46"], [.55, "#3b1d5e"], [1, "#7a2d63"]]);
      c.fillRect(0, 0, l, a);
      for (let k = 0; k < 5; k++) {
        c.beginPath();
        c.moveTo(0, a);
        for (let x = 0; x <= l + 16; x += 16) {
          c.lineTo(x, a * (.5 + k * .09) + Math.sin(x / l * (6 + k) + t * (.25 + k * .06) + k) * a * .06);
        }
        c.lineTo(l, a);
        c.fillStyle = `rgba(${40 + k * 12},${90 - k * 10},${190 - k * 8},.24)`;
        c.fill();
      }
    },
    estrelas(c, l, a, t) {
      c.fillStyle = degrade(c, 0, 0, 0, a, [[0, "#02030a"], [.7, "#0a0f25"], [1, "#1a1533"]]);
      c.fillRect(0, 0, l, a);
      luz(c, l * .72, a * .3, Math.max(l, a) * .45, "rgba(80,60,160,.22)");
      const r = sorteio(11), escala = Math.max(l, a) / 1920;
      for (let i = 0; i < 420; i++) {
        const x = r() * l, y = r() * a, s = (r() ** 3 * 2.6 + .4) * escala, fase = r() * 6.28;
        c.globalAlpha = .35 + .65 * Math.abs(Math.sin(t * (.2 + r() * .8) + fase));
        c.fillStyle = r() > .85 ? "#bcd0ff" : "#fff";
        c.beginPath();
        c.arc(x, y, s, 0, 7);
        c.fill();
      }
      c.globalAlpha = 1;
      const volta = t % 11;
      if (volta < 1) {  // estrela cadente
        const x = l * (.15 + volta * .5), y = a * (.1 + volta * .22);
        c.strokeStyle = degrade(c, x - l * .08, y - a * .035, x, y, [[0, "transparent"], [1, `rgba(255,255,255,${1 - volta})`]]);
        c.lineWidth = 2 * escala;
        c.beginPath();
        c.moveTo(x - l * .08, y - a * .035);
        c.lineTo(x, y);
        c.stroke();
      }
    },
    bolhas(c, l, a, t) {
      c.fillStyle = "#101020";
      c.fillRect(0, 0, l, a);
      const r = sorteio(23), m = Math.max(l, a);
      c.globalCompositeOperation = "lighter";
      for (let i = 0; i < 14; i++) {
        const x = l * (r() + .12 * Math.sin(t * (.05 + r() * .1) + i));
        const y = a * (r() + .14 * Math.cos(t * (.04 + r() * .09) + i * 2));
        luz(c, x, y, m * (.12 + r() * .22), `hsla(${200 + r() * 160},80%,55%,.33)`);
      }
      c.globalCompositeOperation = "source-over";
    },
    horizonte(c, l, a, t) {
      const h = a * .62;
      c.fillStyle = degrade(c, 0, 0, 0, h, [[0, "#0b0522"], [.65, "#2b0b4e"], [1, "#a02a78"]]);
      c.fillRect(0, 0, l, h);
      const raio = Math.min(l, a) * .2;
      c.save();
      c.beginPath();
      c.rect(0, 0, l, h);
      c.clip();
      c.fillStyle = degrade(c, 0, h - raio * 1.5, 0, h, [[0, "#ffd86b"], [1, "#ff3d8a"]]);
      c.beginPath();
      c.arc(l / 2, h - raio * .45, raio, 0, 7);
      c.fill();
      c.fillStyle = "#3a1060";
      for (let i = 0; i < 6; i++) c.fillRect(0, h - raio * .75 + i * raio * .13, l, raio * .012 * (i + 2));
      c.restore();
      c.fillStyle = degrade(c, 0, h, 0, a, [[0, "#1a0634"], [1, "#05020f"]]);
      c.fillRect(0, h, l, a - h);
      c.strokeStyle = "rgba(120,220,255,.55)";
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
  };

  // cria um canvas que anima sozinho; `pausado()` diz quando parar de gastar processador
  function criar(tema, pausado) {
    const tela = document.createElement("canvas");
    const c = tela.getContext("2d");
    let ultimo = 0, tempo = 20;
    function quadro(agora) {
      if (ultimo && !tela.isConnected) return;  // saiu da cena: o laço termina
      requestAnimationFrame(quadro);
      if (ultimo && agora - ultimo < 40) return;  // ~25 quadros por segundo bastam
      const l = tela.clientWidth, a = tela.clientHeight;
      if (!l || !a) return;
      const mudou = tela.width !== l || tela.height !== a;
      if (ultimo && pausado() && !mudou) return;
      if (ultimo && !pausado()) tempo += Math.min(agora - ultimo, 100) / 1000 * (+tela.dataset.velocidade || 1);
      ultimo = agora;
      if (mudou) { tela.width = l; tela.height = a; }
      TEMAS[tema](c, l, a, tempo);
    }
    requestAnimationFrame(quadro);
    return tela;
  }

  // um quadro só, para miniaturas
  const desenhar = (tema, tela) => TEMAS[tema] && TEMAS[tema](tela.getContext("2d"), tela.width, tela.height, 20);

  return {criar, desenhar, temas: Object.keys(TEMAS)};
})();
