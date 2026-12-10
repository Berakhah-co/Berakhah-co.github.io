/*
 * Origen de la tienda para berakhahmedellin.shop (index.html y las fichas producto/<CÓDIGO>/).
 *
 * La tienda real corre en Render y se muestra dentro de un iframe (PythonAnywhere quedó apagado).
 *   PRINCIPAL: la que ven todos los clientes. Render gratis se duerme sin visitas y tarda ~1 min en despertar:
 *              se espera hasta 70 s y, si no avisa que cargó, se muestra lo que haya.
 *   Visitas:   la tienda pregunta (ORIGEN_VISITA?) de dónde llegó la persona; aquí se guarda el referido y los
 *              parámetros de llegada (utm_*, fbclid, gclid) antes de que la dirección visible se limpie.
 *              ?no_contar=1 deja de contar las visitas de este navegador (dueños); ?no_contar=0 lo revierte.
 *   Pruebas:   ?origen=<clave de SERVIDORES> · ?origen=auto (volver a lo normal). Queda guardado solo en ese
 *              navegador y no se muestra en la página: el servidor elegido se ve en la consola (F12).
 *   Meta:      el píxel de Meta carga SOLO cuando la tienda pide un evento (META_EVENTO), y la tienda lo pide solo si la
 *              dueña encendió la medición en el panel. Cada evento lleva el id con el que el servidor manda el mismo
 *              a la API de conversiones (Meta lo cuenta una vez); las cookies _fbp/_fbc vuelven a la tienda.
 */
window.BerakhahTienda = (function () {
  'use strict';

  var SERVIDORES = {
    render: { nombre: 'Render', url: 'https://berakahhshop.onrender.com', espera: 70000 } // Render gratis tarda ~1 min si estaba dormido
  };
  var PRINCIPAL = 'render';
  var CLAVE = 'berakhah_origen';
  // Páginas de un pedido: se muestran apenas cargan (no esperan el aviso de la tienda).
  var SIN_RESPALDO = /^\/(seguimiento|pagar)(\/|\?|$)/;

  function leer() { try { return localStorage.getItem(CLAVE); } catch (e) { return null; } }
  function guardar(v) { try { if (v) localStorage.setItem(CLAVE, v); else localStorage.removeItem(CLAVE); } catch (e) {} }

  var params = new URLSearchParams(window.location.search);
  var pedido = (params.get('origen') || '').toLowerCase();
  if (pedido === 'auto') guardar(null);
  else if (SERVIDORES[pedido]) guardar(pedido);
  var forzado = SERVIDORES[leer()] ? leer() : null;

  // Origen real de la visita (se lee al cargar, antes de que index.html limpie la dirección)
  var LLEGADA_RE = /^(utm_|fbclid$|gclid$|ttclid$|igshid$)/;
  var llegada = new URLSearchParams();
  params.forEach(function (valor, clave) { if (LLEGADA_RE.test(clave)) llegada.append(clave, valor); });
  try {
    if (params.get('no_contar') === '1') localStorage.setItem('bk_no_contar', '1');
    if (params.get('no_contar') === '0') localStorage.removeItem('bk_no_contar');
  } catch (e) {}
  function noContar() { try { return localStorage.getItem('bk_no_contar') === '1'; } catch (e) { return false; } }
  // Si se llegó por 404.html, el referido original viene en ?ref=
  var ORIGEN_VISITA = { type: 'ORIGEN_VISITA', referrer: params.get('ref') || document.referrer || '', llegada: llegada.toString() };

  // ── Medición de Meta (apagada mientras la tienda no pida eventos) ──
  var EVENTOS_META = { PageView: 1, ViewContent: 1, AddToCart: 1, InitiateCheckout: 1, Purchase: 1, Contact: 1 };
  var PROPIOS_META = { ClicRappi: 1 };
  var pixeles = {};

  function cookie(nombre) {
    var m = document.cookie.match(new RegExp('(?:^|; )' + nombre + '=([^;]*)'));
    return m ? decodeURIComponent(m[1]) : '';
  }
  function cargarPixel() {   // el código oficial de Meta, cargado a pedido
    if (window.fbq) return;
    var n = window.fbq = function () { if (n.callMethod) n.callMethod.apply(n, arguments); else n.queue.push(arguments); };
    if (!window._fbq) window._fbq = n;
    n.push = n; n.loaded = true; n.version = '2.0'; n.queue = [];
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://connect.facebook.net/en_US/fbevents.js';
    document.head.appendChild(s);
  }
  function datosMeta(d) {   // solo lo que Meta usa, con tipos simples
    var r = {};
    if (!d || typeof d !== 'object') return r;
    if (typeof d.value === 'number' && isFinite(d.value)) r.value = d.value;
    if (d.currency === 'COP') r.currency = 'COP';
    if (d.content_type === 'product') r.content_type = 'product';
    if (Array.isArray(d.content_ids)) r.content_ids = d.content_ids.slice(0, 20).map(function (x) { return String(x).slice(0, 40); });
    if (typeof d.origen === 'string') r.origen = d.origen.slice(0, 30);
    return r;
  }
  function eventoMeta(msg, fuente, origenTienda) {
    var pixel = String(msg.pixel || ''), nombre = String(msg.nombre || ''), id = String(msg.id || '');
    if (!/^\d{5,20}$/.test(pixel) || !(EVENTOS_META[nombre] || PROPIOS_META[nombre]) || !/^[\w.-]{6,64}$/.test(id)) return;
    if (!pixeles[pixel]) {
      pixeles[pixel] = true;
      // Llegó por un anuncio: el clic (fbclid) queda en la cookie _fbc antes de que el píxel arranque (la dirección
      // visible ya se limpió)
      var clic = llegada.get('fbclid');
      if (clic && /^[\w-]{10,500}$/.test(clic) && !cookie('_fbc')) {
        document.cookie = '_fbc=fb.1.' + Date.now() + '.' + clic + '; max-age=7776000; path=/; SameSite=Lax; Secure';
      }
      cargarPixel();
      window.fbq('set', 'autoConfig', false, pixel);   // sin eventos automáticos: solo los que manda la tienda
      window.fbq('init', pixel);
    }
    window.fbq(PROPIOS_META[nombre] ? 'trackSingleCustom' : 'trackSingle', pixel, nombre, datosMeta(msg.datos), { eventID: id });
    setTimeout(function () {   // _fbp/_fbc existen cuando el píxel ya cargó
      try { fuente.postMessage({ type: 'META_COOKIES', fbp: cookie('_fbp'), fbc: cookie('_fbc') }, origenTienda); } catch (e) {}
    }, 1500);
  }

  // El cliente nunca ve desde qué servidor carga la tienda: solo queda en la consola del navegador (F12)
  function aviso(texto) {
    if (window.console) console.info('[Berakhah] ' + texto);
  }

  /**
   * iniciar({ iframe, ruta, alCargar, alNavegar })
   *   ruta:      ruta de la tienda a abrir, con sus datos (ej. '/producto/B-98' o '/seguimiento?pedido=1&tel=4567')
   *   alCargar:  la tienda respondió de verdad (no una página de error del hosting)
   *   alNavegar: la clienta cambió de página dentro de la tienda (recibe la ruta)
   */
  function iniciar(op) {
    var iframe = op.iframe;
    var ruta = op.ruta || '/';
    var actual = forzado || PRINCIPAL;
    var origen = '';
    var respondio = false;
    var temporizador = null;

    function cargar(clave) {
      actual = clave;
      origen = new URL(SERVIDORES[clave].url).origin; // event.origin nunca trae barra final
      respondio = false;
      iframe.src = origen + ruta;
      if (forzado) aviso('Tienda desde ' + SERVIDORES[clave].nombre + ' (solo en este navegador · ?origen=auto para volver)');
      else if (clave !== PRINCIPAL) aviso('Tienda de respaldo: ' + SERVIDORES[clave].nombre);
      clearTimeout(temporizador);
      if (SIN_RESPALDO.test(ruta)) {
        iframe.addEventListener('load', function listo() {
          iframe.removeEventListener('load', listo);
          respondio = true;
          if (op.alCargar) op.alCargar();
        });
        return;
      }
      temporizador = setTimeout(function () {
        if (respondio) return;
        var otra = Object.keys(SERVIDORES).filter(function (k) { return k !== clave; })[0];
        if (!forzado && clave === PRINCIPAL && otra) {
          console.warn('[Berakhah] ' + SERVIDORES[clave].nombre + ' no respondió; cargando ' + SERVIDORES[otra].nombre + '.');
          cargar(otra);
        } else if (op.alCargar) {
          op.alCargar(); // sin más opciones: se muestra lo que haya
        }
      }, SERVIDORES[clave].espera);
    }

    window.addEventListener('message', function (event) {
      if (event.origin !== origen || !event.data) return;
      var url = String(event.data.url || '');

      if (event.data.type === 'ORIGEN_VISITA?') {
        ORIGEN_VISITA.no_contar = noContar();
        ORIGEN_VISITA.fbp = cookie('_fbp');   // vacías si nunca se encendió la medición de Meta
        ORIGEN_VISITA.fbc = cookie('_fbc');
        event.source.postMessage(ORIGEN_VISITA, event.origin);
        return;
      }

      if (event.data.type === 'META_EVENTO') {
        if (!noContar()) eventoMeta(event.data, event.source, event.origin);
        return;
      }

      if (event.data.type === 'NAV') {
        if (!respondio) {
          respondio = true;
          clearTimeout(temporizador);
          if (op.alCargar) op.alCargar();
        }
        ruta = String(event.data.path || '/');
        if (op.alNavegar) op.alNavegar(ruta);
      } else if (event.data.type === 'WHATSAPP_REDIRECT') {
        if (/^https:\/\/(wa\.me|api\.whatsapp\.com)\//.test(url)) window.location.href = url;
      } else if (event.data.type === 'RAPPI_OPEN') {
        // Chrome Android no deja que el iframe (otro dominio) abra la app de Rappi:
        // la navegación se hace desde esta página, que hereda el toque del usuario.
        if (/^(intent:\/\/com\.grability\.rappi|gbrappi:\/\/|https:\/\/www\.rappi\.com\.co\/)/.test(url)) {
          event.source.postMessage({ type: 'RAPPI_OPEN_ACK' }, event.origin);
          window.location.href = url;
        }
      }
    });

    cargar(actual);
  }

  return { iniciar: iniciar, SERVIDORES: SERVIDORES, PRINCIPAL: PRINCIPAL };
})();
