/* Puente entre el panel de la cartera y el servidor.
 *
 * El panel (panel/cartera-maipo.html) se escribió para una base con la forma
 * window.claude.use('db'): db.collection(x).onSnapshot(cb), db.doc('gestion/<bip>').set(v).
 * Este archivo da esa misma forma sobre el servidor, para usar el panel sin reescribirlo:
 *  - 'sistema' se arma con los registros y documentos que el servidor deja ver a esta sesión;
 *  - 'gestion' lee y guarda la gestión por BIP (el servidor decide quién puede guardar);
 *  - ambos se refrescan solos cuando el servidor avisa un cambio (carga nueva o gestión editada).
 * La sesión vive solo en sessionStorage: al cerrar la ventana hay que volver a entrar.
 */
(function () {
  'use strict';
  const SESION = 'cartera.sesion';
  const RESERVADO = 'Reservado (persona natural)';

  function sesion() {
    try {
      const s = JSON.parse(sessionStorage.getItem(SESION) || 'null');
      if (!s || !s.token) return null;
      const exp = JSON.parse(atob(s.token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).exp;
      if (exp * 1000 < Date.now() + 60000) return null;
      return s;
    } catch (_) { return null; }
  }
  const s0 = sesion();
  if (!s0) { sessionStorage.removeItem(SESION); location.replace('index.html'); return; }

  async function api(metodo, ruta, cuerpo) {
    const s = sesion();
    if (!s) { salir(); throw { code: 'not_granted' }; }
    const r = await fetch(ruta, {
      method: metodo,
      headers: { 'Content-Type': 'application/json', Authorization: s.token },
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      cache: 'no-store',
    });
    if (r.status === 401) { salir(); throw { code: 'not_granted' }; }
    if (!r.ok) throw { code: r.status === 400 || r.status === 403 || r.status === 404 ? 'invalid_argument' : 'unavailable', status: r.status };
    return r.status === 204 ? null : r.json();
  }
  async function todos(coleccion, campos) {
    let out = [], pagina = 1;
    for (;;) {
      const q = new URLSearchParams({ page: pagina, perPage: 500, skipTotal: 1, fields: campos || '' });
      const r = await api('GET', `/api/collections/${coleccion}/records?${q}`);
      out = out.concat(r.items);
      if (r.items.length < 500) return out;
      pagina++;
    }
  }
  function salir() { sessionStorage.removeItem(SESION); location.replace('index.html'); }
  // Una clave cambiada o una cuenta desactivada invalidan la sesión: se comprueba al abrir.
  fetch('/api/collections/users/auth-refresh', { method: 'POST', headers: { Authorization: s0.token } })
    .then(r => { if (r.status === 401 || r.status === 403 || r.status === 404) salir(); }).catch(() => {});

  /* --- sistema: arma los documentos del panel a partir de los registros --- */
  const comunaDeBip = {};
  function conPersonas(tipo, datos, personas) {
    const d = Object.assign({}, datos, personas || {});
    if (datos && datos.personaReservada && !personas) {
      if (tipo === 'proyecto') { d.empresa = RESERVADO; d.rutEmpresa = ''; } else { d.proveedor = RESERVADO; }
    }
    return d;
  }
  function historialCon(datos, personas) {
    if (!personas || !personas.length) return datos;
    return datos.map(e => {
      const p = personas.find(x => x.carga === e.carga);
      return p ? Object.assign({}, e, { cambios: Object.assign({}, e.cambios || {}, p.cambios) }) : e;
    });
  }
  async function armarSistema() {
    const [regs, docsG] = await Promise.all([
      todos('registros', 'tipo,clave,bip,grupo,comuna,datos,personas'),
      todos('documentos', 'clave,datos'),
    ]);
    const g = {}; docsG.forEach(d => { g[d.clave] = d.datos || {}; });
    const docs = { meta: g.meta || {}, cargas: g.cargas || { items: [] }, libro: { items: [] }, movimientos: { items: [] },
      historial: { items: {} }, cuadratura: Object.assign({ items: [] }, g.cuadratura_meta || {}),
      sgd: Object.assign({ items: {} }, g.sgd_meta || {}), temas: Object.assign({ items: {} }, g.temas_meta || {}) };
    for (const r of regs) {
      if (r.comuna && r.bip) comunaDeBip[r.bip] = comunaDeBip[r.bip] || r.comuna;
      switch (r.tipo) {
        case 'proyecto': (docs['proyectos_' + r.grupo] = docs['proyectos_' + r.grupo] || { items: [] }).items.push(conPersonas(r.tipo, r.datos, r.personas)); break;
        case 'libro': docs.libro.items.push(conPersonas(r.tipo, r.datos, r.personas)); break;
        case 'movimiento': docs.movimientos.items.push(conPersonas(r.tipo, r.datos, r.personas)); break;
        case 'cuadratura': docs.cuadratura.items.push(r.datos); break;
        case 'historial': docs.historial.items[r.clave] = historialCon(r.datos || [], r.personas); break;
        case 'sgd': docs.sgd.items[r.clave] = r.datos; break;
        case 'tema': docs.temas.items[r.clave] = r.datos; break;
      }
    }
    return docs;
  }
  function instantanea(docs, previos) {
    const ids = Object.keys(docs);
    return {
      docs: ids.map(id => ({ id, data: () => docs[id] })),
      docChanges: () => previos.filter(id => !ids.includes(id)).map(id => ({ type: 'removed', doc: { id } })),
    };
  }

  /* --- gestión por BIP --- */
  const gestionId = {};
  async function leerGestion() {
    const regs = await todos('gestion', 'id,bip,comuna,datos');
    const g = {};
    regs.forEach(r => { gestionId[r.bip] = r.id; g[r.bip] = r.datos || {}; if (r.comuna) comunaDeBip[r.bip] = comunaDeBip[r.bip] || r.comuna; });
    return g;
  }
  async function guardarGestion(bip, datos) {
    if (gestionId[bip]) {
      await api('PATCH', `/api/collections/gestion/records/${gestionId[bip]}`, { datos });
    } else {
      if (!comunaDeBip[bip]) throw { code: 'invalid_argument' };
      const r = await api('POST', '/api/collections/gestion/records', { bip, comuna: comunaDeBip[bip], datos });
      gestionId[bip] = r.id;
    }
  }

  /* --- avisos en vivo (Server-Sent Events del servidor) --- */
  const oyentes = { documentos: [], gestion: [] };
  let fuente = null;
  function conectarAvisos() {
    if (fuente) return;
    fuente = new EventSource('/api/realtime');
    fuente.addEventListener('PB_CONNECT', async ev => {
      const clientId = JSON.parse(ev.data).clientId;
      try { await api('POST', '/api/realtime', { clientId, subscriptions: ['documentos/*', 'gestion/*'] }); } catch (_) {}
    });
    fuente.addEventListener('documentos/*', ev => {
      const d = JSON.parse(ev.data);
      if (d.record && d.record.clave === 'meta') oyentes.documentos.forEach(f => f());
    });
    fuente.addEventListener('gestion/*', () => oyentes.gestion.forEach(f => f()));
    fuente.onerror = () => { /* EventSource reintenta solo */ };
  }
  function demorado(f, ms) { let t; return () => { clearTimeout(t); t = setTimeout(f, ms); }; }

  const db = {
    collection(nombre) {
      return {
        onSnapshot(cb, err) {
          if (nombre === 'sistema') {
            let previos = [];
            const cargar = async () => {
              try { const docs = await armarSistema(); cb(instantanea(docs, previos)); previos = Object.keys(docs); avisoCarga(docs.meta); }
              catch (e) { if (err) err(e); }
            };
            cargar(); oyentes.documentos.push(demorado(cargar, 1500)); conectarAvisos();
          } else if (nombre === 'gestion') {
            const cargar = async () => {
              try { const g = await leerGestion(); cb({ docs: Object.keys(g).map(id => ({ id, data: () => g[id] })), docChanges: () => [] }); }
              catch (e) { if (err) err(e); }
            };
            cargar(); oyentes.gestion.push(demorado(cargar, 500)); conectarAvisos();
          }
          return () => {};
        },
      };
    },
    doc(ruta) {
      const [col, id] = ruta.split('/');
      return {
        async set(v) {
          if (col !== 'gestion') throw { code: 'not_granted' };
          await guardarGestion(id, v);
        },
      };
    },
  };
  const puedeEditar = ['admin', 'editor'].includes(s0.rol);
  const usuario = { can: async permiso => permiso === 'data.write' ? puedeEditar : false };

  window.claude = Object.assign(window.claude || {}, {
    use: async que => (que === 'db' ? db : que === 'user' ? usuario : null),
  });

  /* --- barra de sesión --- */
  let ultimaCarga = null;
  function avisoCarga(meta) {
    const c = meta && meta.cargado;
    if (ultimaCarga && c && c !== ultimaCarga) toastPropio('Llegó una carga nueva: datos actualizados');
    ultimaCarga = c || ultimaCarga;
  }
  function toastPropio(texto) {
    const t = document.createElement('div');
    t.className = 'sesion-aviso'; t.textContent = texto; document.body.appendChild(t);
    setTimeout(() => t.remove(), 5000);
  }
  const NOMBRE_ROL = { admin: 'Administrador', editor: 'Editor', consulta: 'Solo consulta' };
  addEventListener('DOMContentLoaded', () => {
    const css = document.createElement('style');
    css.textContent = '.sesion-barra{position:fixed;right:12px;bottom:12px;z-index:50;display:flex;gap:8px;align-items:center;' +
      'background:#0f3a5d;color:#fff;font:12px/1.2 system-ui,sans-serif;padding:6px 10px;border-radius:8px;box-shadow:0 2px 8px #0003}' +
      '.sesion-barra button{background:#eb4606;color:#fff;border:0;border-radius:6px;padding:4px 8px;cursor:pointer;font:inherit}' +
      '.sesion-aviso{position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:60;background:#671CA8;color:#fff;' +
      'font:13px system-ui,sans-serif;padding:8px 14px;border-radius:8px}';
    document.head.appendChild(css);
    const b = document.createElement('div');
    b.className = 'sesion-barra';
    const quien = document.createElement('span');
    quien.textContent = `${s0.email} · ${NOMBRE_ROL[s0.rol] || s0.rol}`;
    const boton = document.createElement('button');
    boton.type = 'button'; boton.textContent = 'Salir';
    boton.onclick = () => { if (fuente) fuente.close(); salir(); };
    if (s0.rol === 'admin') {
      const adm = document.createElement('button');
      adm.type = 'button'; adm.textContent = 'Usuarios y bitácora';
      adm.onclick = () => { location.href = 'admin.html'; };
      b.append(quien, adm, boton);
    } else b.append(quien, boton);
    document.body.appendChild(b);
  });
})();
