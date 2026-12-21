// Conta os quadros desenhados pelo jogo e, se pedido, limita. Só mexe no desenho: o jogo em si não para.
(function () {
  if (window.__hub || !window.requestAnimationFrame) return;
  var ehHuntera = /huntera\.com\.br$/i.test(location.hostname);
  var real = window.requestAnimationFrame.bind(window);
  var h = window.__hub = { limite: 0, pausarGrafico: false, fps: 0, quadros: 0, desde: performance.now() };
  var fila = new Map(), numero = 0, proximo = 0, rodando = false, timer = 0;
  // Aba sem gráfico: o jogo passa a se ver oculto, como numa aba minimizada de verdade.
  // Ele mesmo para o desenho e descarta os efeitos (danos, magias, falas). Sem isso, a 5 FPS
  // ele seguia em câmera lenta, acumulava horas de efeitos e soltava tudo ao voltar a aba.
  if (ehHuntera) {
    var proto = Document.prototype;
    var dOculto = Object.getOwnPropertyDescriptor(proto, 'hidden');
    var dEstado = Object.getOwnPropertyDescriptor(proto, 'visibilityState');
    var fingir = false;
    if (dOculto && dEstado) {
      Object.defineProperty(document, 'hidden', { configurable: true, get: function () { return fingir || dOculto.get.call(document); } });
      Object.defineProperty(document, 'visibilityState', { configurable: true, get: function () { return fingir ? 'hidden' : dEstado.get.call(document); } });
      h.fingirOculta = function (sim) {
        sim = !!sim;
        if (sim === fingir) return;
        var antes = document.hidden;
        fingir = sim;
        if (document.hidden !== antes) document.dispatchEvent(new Event('visibilitychange'));
      };
    }
  }
  h.definir = function (limite, pausar) {
    var mudou = h.limite !== limite || h.pausarGrafico !== pausar;
    h.limite = limite;
    h.pausarGrafico = pausar;
    if (h.fingirOculta) h.fingirOculta(pausar);
    if (mudou) {
      proximo = 0;
      if (timer) { clearTimeout(timer); timer = 0; if (rodando) agendar(); }
    }
    return h.fps;
  };
  function agendar() {
    if (!fila.size) { rodando = false; return; }
    var lim = h.pausarGrafico && !h.limite ? 5 : h.limite;
    // Em monitores 120-180 Hz, 5 e 15 FPS em setTimeout evitam acordar o VSync/GPU nas abas em segundo plano
    if (!lim || (!document.hidden && lim > 15)) { real(passo); return; }
    var espera = Math.max(15, Math.round(proximo - performance.now()));
    timer = setTimeout(function () { timer = 0; passo(performance.now()); }, espera);
  }
  function passo(agora) {
    var lim = h.pausarGrafico && !h.limite ? 5 : h.limite;
    if (!lim || agora >= proximo - 3) {
      proximo = lim ? (proximo > agora - 1000 / lim ? proximo + 1000 / lim : agora + 1000 / lim) : agora;
      var vez = fila;
      fila = new Map();
      if (vez.size) h.quadros++;
      vez.forEach(function (f) { try { f(agora); } catch (e) { setTimeout(function () { throw e; }); } });
    }
    agendar();
  }
  window.requestAnimationFrame = function (f) {
    fila.set(++numero, f);
    if (!rodando) { rodando = true; agendar(); }
    return numero;
  };
  window.cancelAnimationFrame = function (n) { fila.delete(n); };
  // atualiza o contador de FPS sem interferir nas animações do Midgard
  var ultimoPause = null;
  var parados = new Set();
  function atualizarAnimacoes() {
    if (!ehHuntera) return;
    var devePausar = !!(h.limite || h.pausarGrafico);
    if (devePausar === ultimoPause) return;
    ultimoPause = devePausar;
    if (devePausar) {
      document.getAnimations().forEach(function (a) {
        if (a.playState === 'running' && a.effect && a.effect.getTiming().iterations === Infinity) { a.pause(); parados.add(a); }
      });
    } else if (parados.size) {
      parados.forEach(function (a) { if (a.playState === 'paused') a.play(); });
      parados.clear();
    }
    parados.forEach(function (a) { if (!a.effect || !a.effect.target || !a.effect.target.isConnected) parados.delete(a); });
  }
  setInterval(function () {
    atualizarAnimacoes();
    var agora = performance.now();
    h.fps = Math.round(h.quadros * 1000 / (agora - h.desde));
    h.quadros = 0;
    h.desde = agora;
  }, 1000);

  // Vigia do vídeo da Twitch: depois de minimizar o Hub ou trocar de aba, o player fica "carregando"
  // e o bônus de stamina some. Sem o ícone por 25 s com a aba realmente visível, recarrega só o player.
  if (ehHuntera) {
    var semIcone = 0, ultimaRecarga = 0;
    var realOculta = function () { try { return dOculto ? dOculto.get.call(document) : document.hidden; } catch (e) { return false; } };
    setInterval(function () {
      var ifr = document.querySelector('iframe[src*="player.twitch.tv"]');
      if (!ifr || !ifr.getBoundingClientRect().width || realOculta()) { semIcone = 0; return; }
      if (document.querySelector('.hud-status-twitch-stamina')) { semIcone = 0; return; }
      semIcone += 5;
      if (semIcone >= 25 && performance.now() - ultimaRecarga > 120000) {
        ultimaRecarga = performance.now(); semIcone = 0;
        var src = ifr.src; ifr.src = 'about:blank';
        setTimeout(function () { ifr.src = src; }, 500);
      }
    }, 5000);
  }
})();
