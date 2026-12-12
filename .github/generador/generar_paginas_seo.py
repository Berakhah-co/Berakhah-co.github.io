"""Genera páginas estáticas de producto para que Google indexe la tienda en berakhahmedellin.shop.

La tienda real vive dentro de un iframe (index.html de GitHub Pages → Render), así que Google no ve
cada producto en tu dominio. Este script crea en la raíz del repositorio:

    producto/<CÓDIGO>/index.html   página con el contenido del producto (título, foto, precio, descripción,
                                   datos estructurados) que además carga la ficha real de la tienda encima
    sitemap.xml                    lista de páginas para Google
    pedir-rappi.html (fijo)        enlace de anuncios e Instagram berakhahmedellin.shop/pedir-rappi?c=…
    rappi.html (fijo)              enlace corto para escribir a mano: berakhahmedellin.shop/rappi
    enlaces.html (fijo)            enlace de la biografía de Instagram: berakhahmedellin.shop/enlaces
    manifest.webmanifest, app-sw.js (fijos)   app instalable: «Instalar la app» en celulares
    robots.txt                     indica dónde está el sitemap
    index.html (catálogo)          lista de productos con enlace a su ficha, entre CATALOGO-SEO:INICIO y FIN

La tienda se carga desde Render según tienda-origen.js.

Tarea diaria: el repositorio del sitio lleva una copia de este script (.github/generador/) y el flujo
.github/workflows/fichas-diarias.yml (su original es tools/sitio/fichas-diarias.yml). Cada día lo corre GitHub Actions
allá mismo y publica solo si cambió algo: una joya nueva, una que se ocultó, un precio o una que se agotó. Las dos
copias se actualizan al publicar con --sitio. En el sitemap, cada ficha conserva su fecha mientras no cambie.

IMPORTANTE: berakhahmedellin.shop se publica desde OTRO repositorio, Berakhah-co/Berakhah-co.github.io.
Los archivos se generan aquí y con --sitio se copian a tu copia local de ese repositorio.

Uso (desde la raíz del repositorio):
    python tools/sitio/generar_paginas_seo.py                  # toma los productos de la tienda en línea
    python tools/sitio/generar_paginas_seo.py --sitio ../Berakhah-co.github.io
    python tools/sitio/generar_paginas_seo.py --backend http://127.0.0.1:5000

Después haz commit y push en Berakhah-co.github.io (eso publica el sitio). Vuelve a correrlo cuando cambien productos.
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/sitio → raíz
SITE = 'https://berakhahmedellin.shop'
DEFAULT_BACKEND = 'https://berakahhshop.onrender.com'
PHOTOS_BASE = 'https://raw.githubusercontent.com/Berakhah-co/berakahhshop-pictures/main/'
PRODUCT_DIR = os.path.join(ROOT, 'producto')
SAFE_ID = re.compile(r'^[A-Za-z0-9-]{1,40}$')

PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <meta name="description" content="{description}">
    <link rel="canonical" href="{url}">
    <link rel="icon" href="/favicon.ico" sizes="any">
    <link rel="icon" href="/static/iconos/favicon-32.png" type="image/png" sizes="32x32">
    <link rel="apple-touch-icon" href="/static/iconos/apple-touch-icon.png">
    <link rel="manifest" href="/manifest.webmanifest">
    <meta name="theme-color" content="#f9f8f6">
    <meta property="og:type" content="product">
    <meta property="og:site_name" content="Berakhah Medellín">
    <meta property="og:title" content="{name}">
    <meta property="og:description" content="{description}">
    <meta property="og:url" content="{url}">
    <meta property="og:image" content="{image}">
    <meta property="product:price:amount" content="{price_raw}">
    <meta property="product:price:currency" content="COP">
    <meta name="twitter:card" content="summary_large_image">
    <script type="application/ld+json">{jsonld}</script>
    <style>
        html, body {{ margin: 0; height: 100%; background: #f9f8f6; color: #3a3a3a; font-family: "Outfit", -apple-system, "Segoe UI", sans-serif; }}
        .seo {{ max-width: 720px; margin: 0 auto; padding: 24px 16px 48px; }}
        .seo img {{ width: 100%; max-width: 480px; aspect-ratio: 1; object-fit: cover; border-radius: 16px; display: block; margin: 0 auto 16px; }}
        .seo h1 {{ font-size: 1.5rem; margin: 0 0 8px; }}
        .seo .price {{ font-size: 1.3rem; font-weight: 700; color: #8a7553; }}
        .seo .agotada {{ margin-top: 6px; color: #8a6a2e; font-weight: 600; }}
        .seo p {{ line-height: 1.6; white-space: pre-line; }}
        .seo a {{ color: #8a7553; font-weight: 600; }}
        /* El iframe aparece cuando la tienda cargó: mientras tanto se ve la ficha (foto, nombre y precio) */
        #tienda {{ position: fixed; inset: 0; width: 100%; height: 100%; border: 0; background: #fff; opacity: 0; transition: opacity .3s ease; }}
        #tienda.lista {{ opacity: 1; }}
    </style>
</head>
<body>
    <main class="seo">
        <img src="{image}" alt="{name}" width="480" height="480">
        <h1>{name}</h1>
        <div class="price">{price}</div>{agotada}
        <p>{body}</p>
        <p>Joyería con propósito en Medellín · Empaque de regalo incluido · Envíos a toda Colombia.</p>
        <p><a href="/?p=/producto/{id_url}">Ver en la tienda Berakhah</a> · <a href="/">Ver todo el catálogo</a></p>
    </main>
    <iframe id="tienda" title="{name} - Berakhah Medellín"
        allow="fullscreen; geolocation; encrypted-media"></iframe>
    <!-- La ficha real de la tienda va en el iframe (Render): ver /tienda-origen.js -->
    <script src="/tienda-origen.js"></script>
    <script>
        if ('serviceWorker' in navigator) navigator.serviceWorker.register('/app-sw.js').catch(function () {{}});
        BerakhahTienda.iniciar({{
            iframe: document.getElementById('tienda'),
            ruta: '/producto/{id_url}',
            alCargar: function () {{ document.getElementById('tienda').classList.add('lista'); }},
            alNavegar: function (path) {{
                if (path !== '/producto/{id_url}') window.history.replaceState(null, '', path);
            }}
        }});
    </script>
</body>
</html>
"""


def fetch_products(backend, intentos=3, espera=30):
    """El catálogo público. Render gratis puede estar dormido (~1 min para despertar) o arrancando (503): reintenta."""
    ultimo = None
    for n in range(intentos):
        try:
            with urllib.request.urlopen(backend.rstrip('/') + '/api/products', timeout=120) as res:
                return json.loads(res.read().decode('utf-8'))
        except Exception as e:  # red, 503 mientras arranca o una respuesta cortada
            ultimo = e
            if n + 1 < intentos:
                print(f"La tienda no respondió ({type(e).__name__}); otro intento en {espera} s…", flush=True)
                time.sleep(espera)
    sys.exit(f"No se pudo leer el catálogo de la tienda ({type(ultimo).__name__}): no se tocó nada.")


def image_url(path):
    if not path:
        return PHOTOS_BASE + 'Logo.jpg'
    if str(path).startswith('http'):
        return path
    return PHOTOS_BASE + str(path).lstrip('/')


def money(n):
    return '$' + f"{float(n or 0):,.0f}".replace(',', '.')


def build_page(p, backend):
    pid = p['id']
    url = f"{SITE}/producto/{pid}/"
    images = [image_url(i) for i in (p.get('images') or [])] or [image_url(None)]
    desc_full = (p.get('description') or '').strip()
    short = re.sub(r'\s+', ' ', desc_full)[:150].rstrip()
    description = f"{p['name']} por {money(p.get('price'))}. Joyería en Medellín con empaque de regalo y envíos a toda Colombia. {short}"[:300]
    jsonld = {
        '@context': 'https://schema.org',
        '@type': 'Product',
        'name': p['name'],
        'sku': pid,
        'image': images[:5],
        'description': desc_full[:2000] or p['name'],
        'brand': {'@type': 'Brand', 'name': 'Berakhah'},
        'category': p.get('category') or 'Joyería',
        'offers': {
            '@type': 'Offer',
            'url': url,
            'priceCurrency': 'COP',
            'price': int(float(p.get('price') or 0)),
            'availability': 'https://schema.org/InStock' if int(p.get('stock') or 0) > 0 else 'https://schema.org/OutOfStock',
            'itemCondition': 'https://schema.org/NewCondition',
            'seller': {'@type': 'Organization', 'name': 'Berakhah Medellín'},
        },
    }
    esc = html.escape
    agotada = '' if int(p.get('stock') or 0) > 0 else '\n        <div class="agotada">Agotada por ahora</div>'
    return PAGE.format(
        title=esc(f"{p['name']} | Berakhah Medellín"),
        agotada=agotada,
        description=esc(description),
        url=esc(url),
        name=esc(p['name']),
        image=esc(images[0]),
        price=esc(money(p.get('price'))),
        price_raw=int(float(p.get('price') or 0)),
        body=esc(desc_full or p['name']),
        id_url=esc(pid),
        jsonld=json.dumps(jsonld, ensure_ascii=False).replace('</', '<\\/'),
    )


def category_name(p):
    return (p.get('category') or 'Joyería').strip().capitalize()


def write_home_catalog(products):
    """Catálogo legible para Google en la portada: categorías con enlaces a cada ficha (detrás de la tienda)."""
    esc = html.escape
    groups = {}
    for p in products:
        groups.setdefault(category_name(p), []).append(p)
    parts = ['    <!-- CATALOGO-SEO:INICIO -->',
             '    <main class="seo-home">',
             '      <h1>Berakhah — Joyería con propósito en Medellín</h1>',
             '      <p>Collares, anillos ajustables, aretes, candongas y pulseras con significado. Empaque de regalo '
             'incluido, entrega rápida en Medellín y el Valle de Aburrá y envíos a toda Colombia.</p>']
    for cat in sorted(groups, key=lambda c: (-len(groups[c]), c)):
        parts += ['      <section>', f'        <h2>{esc(cat)}</h2>', '        <ul>']
        for p in groups[cat]:
            parts.append(f'          <li><a href="/producto/{esc(p["id"])}/">{esc(p["name"])}</a> · {esc(money(p.get("price")))}</li>')
        parts += ['        </ul>', '      </section>']
    parts += ['    </main>', '    <!-- CATALOGO-SEO:FIN -->']
    path = os.path.join(ROOT, 'index.html')
    with open(path, encoding='utf-8', newline='') as f:
        page = f.read()
    start = page.find('    <!-- CATALOGO-SEO:INICIO -->')
    end = page.find('<!-- CATALOGO-SEO:FIN -->')
    if start < 0 or end < 0:
        print('Aviso: index.html no tiene las marcas CATALOGO-SEO; no se actualizó el catálogo de la portada.')
        return
    end += len('<!-- CATALOGO-SEO:FIN -->')
    eol = '\r\n' if '\r\n' in page else '\n'
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(page[:start] + eol.join(parts) + page[end:])


# Archivos que forman el sitio berakhahmedellin.shop
SITE_FILES = ['index.html', '404.html', 'pedir-rappi.html', 'rappi.html', 'enlaces.html', 'robots.txt', 'sitemap.xml', 'tienda-origen.js',
              'manifest.webmanifest', 'app-sw.js',  # app instalable (PWA)
              os.path.join('static', 'iconos', 'icon-512.png'), os.path.join('static', 'iconos', 'icon-maskable-512.png'),
              os.path.join('static', 'iconos', 'logo-oro.webp'),  # pantalla de carga
              'favicon.ico', os.path.join('static', 'Logo.jpg'), os.path.join('static', 'iconos', 'favicon-32.png'),
              os.path.join('static', 'iconos', 'icon-192.png'), os.path.join('static', 'iconos', 'apple-touch-icon.png')]

# La tarea diaria del sitio (GitHub Actions) corre allá este mismo script con su flujo: se copian al publicar
TAREA_DIARIA = {os.path.join('tools', 'sitio', 'generar_paginas_seo.py'): os.path.join('.github', 'generador', 'generar_paginas_seo.py'),
                os.path.join('tools', 'sitio', 'fichas-diarias.yml'): os.path.join('.github', 'workflows', 'fichas-diarias.yml')}


def refresh_inline_origin():
    """index.html lleva dentro una copia de tienda-origen.js (así funciona aunque se copie solo)."""
    path = os.path.join(ROOT, 'index.html')
    with open(path, encoding='utf-8', newline='') as f:
        page = f.read()
    start = page.find('<!-- TIENDA-ORIGEN:INICIO')
    end = page.find('<!-- TIENDA-ORIGEN:FIN -->')
    if start < 0 or end < 0:
        return
    eol = '\r\n' if '\r\n' in page else '\n'
    with open(os.path.join(ROOT, 'tienda-origen.js'), encoding='utf-8') as f:
        js = f.read().replace('\r\n', '\n').strip()
    js = '\n'.join(('      ' + line) if line else '' for line in js.split('\n'))
    head = page[start:page.find('-->', start) + 3]
    block = eol.join([head, '    <script>', js.replace('\n', eol), '    </script>', '    '])
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(page[:start] + block + page[end:])


def copy_to_site(dest):
    """Copia el sitio a la carpeta del repositorio Berakhah-co.github.io (no hace commit ni push)."""
    dest = os.path.abspath(dest)
    if not os.path.isfile(os.path.join(dest, 'CNAME')):
        sys.exit(f"{dest} no parece el repositorio del sitio (falta el archivo CNAME). No se copió nada.")
    for rel in SITE_FILES:
        os.makedirs(os.path.dirname(os.path.join(dest, rel)) or dest, exist_ok=True)
        shutil.copy2(os.path.join(ROOT, rel), os.path.join(dest, rel))
    for origen, destino in TAREA_DIARIA.items():
        os.makedirs(os.path.dirname(os.path.join(dest, destino)), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, origen), os.path.join(dest, destino))
    shutil.rmtree(os.path.join(dest, 'producto'), ignore_errors=True)
    shutil.copytree(PRODUCT_DIR, os.path.join(dest, 'producto'))
    print(f"Copiado a {dest}. Ahora haz commit y push en ese repositorio para publicarlo.")


def leer_texto(ruta):
    try:
        with open(ruta, encoding='utf-8', newline='') as f:
            return f.read()
    except FileNotFoundError:
        return None


def paginas_actuales():
    """{código: html} de las fichas que hay hoy en producto/."""
    paginas = {}
    if os.path.isdir(PRODUCT_DIR):
        for pid in os.listdir(PRODUCT_DIR):
            texto = leer_texto(os.path.join(PRODUCT_DIR, pid, 'index.html'))
            if texto is not None:
                paginas[pid] = texto
    return paginas


def fechas_del_sitemap():
    """{dirección: fecha} del sitemap.xml actual (vacío si no hay)."""
    texto = leer_texto(os.path.join(ROOT, 'sitemap.xml')) or ''
    return {html.unescape(u): f for u, f in re.findall(r'<loc>([^<]+)</loc><lastmod>([0-9-]{10})</lastmod>', texto)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--backend', default=DEFAULT_BACKEND, help='Tienda de la que se leen los productos')
    parser.add_argument('--sitio', help='Carpeta local del repositorio Berakhah-co.github.io a la que se copia el sitio')
    args = parser.parse_args()

    products = [p for p in fetch_products(args.backend) if SAFE_ID.match(str(p.get('id', '')))]
    if len(products) < 10:
        sys.exit(f"Solo llegaron {len(products)} productos: no se tocan las páginas por precaución.")

    # Lo de antes, para que el sitemap solo cambie la fecha de lo que cambió (y la tarea diaria no publique en vano)
    antes = paginas_actuales()
    fechas = fechas_del_sitemap()
    portada_antes = leer_texto(os.path.join(ROOT, 'index.html'))

    # Se regeneran todas: las de productos que ya no están visibles se borran
    if os.path.isdir(PRODUCT_DIR):
        shutil.rmtree(PRODUCT_DIR)
    nuevas = {}
    for p in products:
        folder = os.path.join(PRODUCT_DIR, p['id'])
        os.makedirs(folder, exist_ok=True)
        nuevas[p['id']] = build_page(p, args.backend)
        with open(os.path.join(folder, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(nuevas[p['id']])

    write_home_catalog(products)
    refresh_inline_origin()

    today = datetime.date.today().isoformat()
    portada = f"{SITE}/"
    entradas = [(portada, today if leer_texto(os.path.join(ROOT, 'index.html')) != portada_antes else fechas.get(portada, today))]
    for p in products:
        url = f"{SITE}/producto/{p['id']}/"
        entradas.append((url, today if antes.get(p['id']) != nuevas[p['id']] else fechas.get(url, today)))
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"  <url><loc>{html.escape(u)}</loc><lastmod>{fecha}</lastmod></url>" for u, fecha in entradas]
    sitemap.append('</urlset>')
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(sitemap) + '\n')
    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    cambiadas = sum(1 for pid, texto in nuevas.items() if antes.get(pid) != texto) + len(set(antes) - set(nuevas))
    print(f"Fichas nuevas o cambiadas: {cambiadas} (de {len(nuevas)}; {len(set(antes) - set(nuevas))} ya no están).")

    print(f"Listo: {len(products)} páginas de producto, catálogo de la portada, sitemap.xml y robots.txt.")
    if args.sitio:
        copy_to_site(args.sitio)
    else:
        print("Para publicarlo: vuelve a correrlo con --sitio <carpeta de Berakhah-co.github.io>, o copia los archivos a mano.")


if __name__ == '__main__':
    main()
