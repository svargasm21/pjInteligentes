/*
 * JS mínimo de las maquetas (no es código de la app):
 * 1) inyecta el sprite de iconos SVG propios (trazo 2 px, 24×24);
 * 2) pinta la barra de maqueta: estados de la pantalla, tema (auto/claro/oscuro) y vista móvil 360 px;
 * 3) muestra/oculta elementos con data-si="estado1 estado2" o data-no="estado".
 * El estado inicial se lee del #hash (p. ej. texto.html#resultado). Tema y vista se recuerdan en
 * sessionStorage solo para navegar entre maquetas.
 */
(function () {
  const P = {
    casa: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M10 20v-6h4v6"/>',
    texto: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>',
    micro: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>',
    diana: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    escudo: '<path d="M12 3 4 6v6c0 4.5 3.4 8.2 8 9 4.6-.8 8-4.5 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    rayo: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    cruz: '<path d="M6 6l12 12M18 6 6 18"/>',
    alerta: '<path d="M10.3 4.2 2.6 18a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    reloj: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    globo: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18"/>',
    chispa: '<path d="M12 3c.6 4.2 2.8 6.4 7 7-4.2.6-6.4 2.8-7 7-.6-4.2-2.8-6.4-7-7 4.2-.6 6.4-2.8 7-7z"/>',
    salir: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3"/><path d="M10 8l-4 4 4 4"/><path d="M6 12h10"/>',
    papelera: '<path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13h10l1-13"/>',
    subir: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    detener: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    flecha: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    volver: '<path d="M19 12H5"/><path d="m11 6-6 6 6 6"/>',
    candado: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    ondas: '<path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 11v2"/>',
    repetir: '<path d="M4 12a8 8 0 0 1 14-5.3L20 9"/><path d="M20 4v5h-5"/><path d="M20 12a8 8 0 0 1-14 5.3L4 15"/><path d="M4 20v-5h5"/>',
    llave: '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9"/><path d="m16 7 3 3"/>',
    jugar: '<path d="M7 4.5v15l12-7.5z"/>',
    birrete: '<path d="M2 9 12 4l10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/>',
    grafico: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  };
  const simbolos = Object.entries(P)
    .map(([k, v]) => `<symbol id="i-${k}" viewBox="0 0 24 24">${v}</symbol>`)
    .join('');
  const logo =
    '<symbol id="logo" viewBox="0 0 32 32">' +
    '<rect x="2" y="13" width="11" height="16" rx="3.5" style="fill:var(--color-primario)"/>' +
    '<rect x="19" y="7" width="11" height="22" rx="3.5" style="fill:var(--color-primario)"/>' +
    '<path d="M7.5 12C9 3.5 21.5 1.5 24.5 6.5" style="fill:none;stroke:var(--color-acento);stroke-width:3.2;stroke-linecap:round"/>' +
    '</symbol>';
  const sprite = document.createElement('div');
  sprite.hidden = true;
  sprite.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg">${simbolos}${logo}</svg>`;
  document.body.prepend(sprite);

  // ----- Tema y vista -----
  const raiz = document.documentElement;
  const body = document.body;
  const guardado = (k, d) => { try { return sessionStorage.getItem(k) || d } catch { return d } };
  const guardar = (k, v) => { try { sessionStorage.setItem(k, v) } catch { /* file:// sin almacenamiento */ } };
  function ponerTema(t) {
    if (t === 'auto') raiz.removeAttribute('data-tema'); else raiz.dataset.tema = t;
    guardar('gw-tema', t); marcar('tema', t);
  }
  function ponerVista(v) { body.dataset.vista = v; guardar('gw-vista', v); marcar('vista', v); }

  // ----- Estados -----
  const estados = (body.dataset.estados || '')
    .split('|').map((s) => s.trim()).filter(Boolean)
    .map((s) => { const i = s.indexOf(':'); return { k: s.slice(0, i), e: s.slice(i + 1) }; });
  function ponerEstado(k) {
    body.dataset.estado = k;
    document.querySelectorAll('[data-si]').forEach((el) => { el.hidden = !el.dataset.si.split(/\s+/).includes(k); });
    document.querySelectorAll('[data-no]').forEach((el) => { el.hidden = el.dataset.no.split(/\s+/).includes(k); });
    marcar('estado', k);
    if (estados.length) history.replaceState(null, '', '#' + k);
  }

  function marcar(grupo, valor) {
    document.querySelectorAll(`[data-grupo="${grupo}"]`).forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.valor === valor)));
  }
  const boton = (g, v, t) => `<button type="button" data-grupo="${g}" data-valor="${v}" aria-pressed="false">${t}</button>`;

  const barra = document.createElement('div');
  barra.className = 'maqueta-barra';
  barra.setAttribute('role', 'region');
  barra.setAttribute('aria-label', 'Controles de la maqueta (no forman parte del diseño)');
  barra.innerHTML =
    `<strong>MAQUETA</strong>` +
    (body.dataset.indice === 'no' ? '' : `<a href="index.html">← Índice</a>`) +
    (estados.length ? `<div class="maqueta-grupo"><span>Estado:</span>${estados.map((s) => boton('estado', s.k, s.e)).join('')}</div>` : '') +
    `<div class="maqueta-grupo"><span>Tema:</span>${boton('tema', 'auto', 'Auto')}${boton('tema', 'claro', 'Claro')}${boton('tema', 'oscuro', 'Oscuro')}</div>` +
    `<div class="maqueta-grupo"><span>Vista:</span>${boton('vista', 'real', 'Ventana')}${boton('vista', 'movil', 'Móvil 360 px')}</div>` +
    (body.dataset.nota ? `<p class="maqueta-nota">${body.dataset.nota}</p>` : '');
  body.prepend(barra);
  barra.addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-grupo]');
    if (!b) return;
    const { grupo, valor } = b.dataset;
    if (grupo === 'estado') ponerEstado(valor);
    if (grupo === 'tema') ponerTema(valor);
    if (grupo === 'vista') ponerVista(valor);
  });

  // Enlaces internos de la maqueta que simulan una acción: <a data-ir="estado">
  document.addEventListener('click', (ev) => {
    const a = ev.target.closest('[data-ir]');
    if (a) { ev.preventDefault(); ponerEstado(a.dataset.ir); window.scrollTo({ top: 0 }); }
  });
  // Los formularios de la maqueta no se envían.
  document.addEventListener('submit', (ev) => ev.preventDefault());

  ponerTema(guardado('gw-tema', 'auto'));
  ponerVista(guardado('gw-vista', 'real'));
  const inicial = location.hash.slice(1);
  if (estados.length) ponerEstado(estados.some((s) => s.k === inicial) ? inicial : estados[0].k);
})();
