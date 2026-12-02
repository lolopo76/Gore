"""Genera web/panel.html desde el panel de siempre (panel/cartera-maipo.html) agregando el puente al servidor.

Uso: python3 -I web/armar_panel.py [--revisar]
Con --revisar no escribe: falla si web/panel.html no está al día (lo usa la integración continua).
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FUENTE = os.path.join(AQUI, "..", "..", "panel", "cartera-maipo.html")
DESTINO = os.path.join(AQUI, "panel.html")
MARCA = "<!-- Generado por servidor/web/armar_panel.py desde panel/cartera-maipo.html: no editar a mano -->\n"

with open(FUENTE, encoding="utf-8") as f:
    html = f.read()
i = html.index("<script>")
# Manifiesto: permite instalar el panel como aplicación desde Edge o Chrome.
CABECERA = ('<link rel="manifest" href="app.webmanifest">\n<link rel="icon" href="icono-192.png">\n'
            '<meta name="theme-color" content="#0f3a5d">\n')
nuevo = html[:i] + '<script src="puente.js"></script>\n' + html[i:] + "\n" + MARCA
nuevo = nuevo.replace("</head>", CABECERA + "</head>", 1)
if "--revisar" in sys.argv:
    with open(DESTINO, encoding="utf-8") as f:
        if f.read() != nuevo:
            sys.exit("web/panel.html no está al día: corre python3 -I servidor/web/armar_panel.py")
    print("web/panel.html al día")
else:
    with open(DESTINO, "w", encoding="utf-8") as f:
        f.write(nuevo)
    print("web/panel.html generado")
