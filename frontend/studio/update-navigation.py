"""Apply the reduced navigation to the existing static dashboard modules."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2] / "nginx/html/dashboard"
menu = root / "js/platform-menu.js"
keys = ["dashboard-harness-loops", "dashboard-agents", "dashboard-ocean",
        "dashboard-ecc", "odoo", "dashboard-harness-casaos"]
text = "".join(line for line in menu.read_text().splitlines(True)
               if not ("{ href:" in line and any("/area/"+key+"/" in line for key in keys)))
for key in keys:
    text = text.replace(", '/dashboard/area/"+key+"/'", "")
menu.write_text(text.replace("BUHO Legal", "BuHo Legal"))
for area in ("escola", "buho"):
    page = root / area / "index.html"
    lines = []
    for line in page.read_text().splitlines(True):
        if re.search(r'href="/dashboard/(ocean|agents|ecc|harness/loops)/"|id="openLoopsBtn"|data-(buho|escola)-bridge="(ocean|ecc|loop)"',line):
            continue
        if "Consulta documentos aquí;" in line:
            line = "              <span>Consulta documentos académicos y contrasta las fuentes con Harness.</span>\n"
        if "Usa un RAG legal privado" in line:
            line = "              <span>Consulta tu biblioteca jurídica privada y verifica las citas.</span>\n"
        lines.append(line.replace("Integracion Harness ECC", "Integración con Harness"))
    page.write_text("".join(lines))
js = root / "buho/js/buho.js"
js.write_text("".join(line for line in js.read_text().splitlines(True)
                     if "<button type=" not in line or "data-start-loop-from-answer" not in line)
              .replace("repasa las citas o ejecuta un AI Loop", "verifica las citas")
              .replace("verifica citas o ejecuta un AI Loop", "verifica las citas"))
