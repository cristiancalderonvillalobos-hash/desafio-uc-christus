"""Página web local para revisar derivaciones.

    python app.py            # abre http://127.0.0.1:8765 en el navegador

Solo escucha en este computador, no usa internet y solo muestra texto ya anonimizado.
"""
import argparse
import csv
import hashlib
import io
import json
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from anonimizar import anonimizar
from componente import BASE, DATOS, SALIDA, escribir_csv, leer_csv, proponer
from reglas import ESPECIALIDADES, PREFERENTE, REGULAR, REVISION, URGENTE

URGENCIAS_FINALES = (URGENTE, PREFERENTE, REGULAR)
MAX_CUERPO = 5_000_000
COLUMNAS = ["clave", "derivacion_id", "especialidad_propuesta", "urgencia_propuesta", "especialidad_final",
            "urgencia_final", "estado", "fecha", "explicacion", "confianza"]


def _celda(valor: str) -> str:
    """Evita que una planilla interprete el contenido como fórmula."""
    return "'" + valor if valor[:1] in ("=", "+", "-", "@", "\t", "\r") else valor


class Lote:
    """Derivaciones cargadas y decisiones tomadas por personas."""

    def __init__(self, ruta_decisiones: Path):
        self.ruta = ruta_decisiones
        self.candado = threading.Lock()
        self.items: dict = {}
        self.nuevas = 0
        self.decisiones = {f["clave"]: f for f in leer_csv(self.ruta)} if self.ruta.exists() else {}

    @staticmethod
    def _item(ident: str, texto: str, edad: str) -> dict:
        r = proponer(texto)
        ident, limpio = anonimizar(ident), anonimizar(texto)
        prioridad = r.prioridad_cola if r.requiere_revision else {PREFERENTE: 4, REGULAR: 5}[r.urgencia]
        return {"clave": hashlib.sha256(f"{ident}\n{limpio}".encode()).hexdigest()[:16],
                "derivacion_id": ident, "edad_rango": anonimizar(edad), "texto": limpio,
                "especialidad": r.especialidad, "urgencia": r.urgencia, "explicacion": r.explicacion,
                "confianza": r.confianza, "requiere_revision": r.requiere_revision,
                "motivos": [anonimizar(m) for m in r.motivos], "prioridad": prioridad}

    def cargar(self, filas: list) -> int:
        if not filas or not {"derivacion_id", "texto"} <= set(filas[0]):
            raise ValueError("El CSV debe tener las columnas derivacion_id y texto, y al menos una fila.")
        items = [self._item(f["derivacion_id"] or "", f["texto"] or "", f.get("edad_rango") or "") for f in filas]
        with self.candado:
            self.items = {i["clave"]: i for i in items}
        return len(self.items)

    def agregar(self, texto: str) -> str:
        with self.candado:
            self.nuevas += 1
            ident = f"NUEVA {datetime.now():%d-%m %H:%M:%S} ({self.nuevas})"
        item = self._item(ident, texto, "")
        with self.candado:
            self.items[item["clave"]] = item
        return item["clave"]

    def vista(self) -> dict:
        with self.candado:
            items = [{**i, "decision": self.decisiones.get(c)} for c, i in self.items.items()]
        items.sort(key=lambda i: (i["prioridad"], i["derivacion_id"]))
        return {"items": items, "especialidades": ESPECIALIDADES, "urgencias": URGENCIAS_FINALES}

    @staticmethod
    def _fila(item: dict, decision: dict | None) -> dict:
        d = decision or {}
        return {"clave": item["clave"], "derivacion_id": item["derivacion_id"],
                "especialidad_propuesta": item["especialidad"], "urgencia_propuesta": item["urgencia"],
                "especialidad_final": d.get("especialidad_final", ""),
                "urgencia_final": d.get("urgencia_final", ""), "estado": d.get("estado", "pendiente"),
                "fecha": d.get("fecha", ""), "explicacion": item["explicacion"], "confianza": item["confianza"]}

    def decidir(self, clave: str, especialidad: str, urgencia: str) -> dict:
        if especialidad not in ESPECIALIDADES or urgencia not in URGENCIAS_FINALES:
            raise ValueError("Elija una especialidad y una urgencia de la lista.")
        with self.candado:
            item = self.items.get(clave)
            if not item:
                raise ValueError("La derivación ya no está cargada. Recargue la página.")
            igual = especialidad == item["especialidad"] and urgencia == item["urgencia"]
            estado = ("resuelta en revisión" if item["urgencia"] == REVISION
                      else "aceptada" if igual else "corregida")
            decision = {"especialidad_final": especialidad, "urgencia_final": urgencia, "estado": estado,
                        "fecha": f"{datetime.now():%Y-%m-%d %H:%M:%S}"}
            self.decisiones[clave] = self._fila(item, decision)
            escribir_csv(self.ruta, COLUMNAS, list(self.decisiones.values()))
            return self.decisiones[clave]

    def descarga(self) -> str:
        salida = io.StringIO()
        w = csv.DictWriter(salida, fieldnames=COLUMNAS[1:], extrasaction="ignore")
        w.writeheader()
        for i in self.vista()["items"]:
            w.writerow({k: _celda(str(v)) for k, v in self._fila(i, i["decision"]).items()})
        return salida.getvalue()


def leer_texto_csv(contenido: str) -> list:
    contenido = contenido.lstrip("\ufeff")
    cabecera = contenido.split("\n", 1)[0]
    separador = ";" if ";" in cabecera and "," not in cabecera else ","
    return list(csv.DictReader(io.StringIO(contenido, newline=""), delimiter=separador))


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):  # sin registro de peticiones
        pass

    def _responder(self, codigo: int, cuerpo: bytes, tipo: str, extra: dict | None = None):
        self.send_response(codigo)
        cabeceras = {
            "Content-Type": tipo, "Content-Length": str(len(cuerpo)), "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                       "connect-src 'self'; base-uri 'none'; form-action 'none'",
            **(extra or {})}
        for nombre, valor in cabeceras.items():
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo: int, datos: dict):
        self._responder(codigo, json.dumps(datos, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _local(self) -> bool:
        # Rechaza peticiones dirigidas con otro nombre u originadas en otra página web.
        puerto = self.server.server_port
        validos = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
        origen = self.headers.get("Origin")
        return (self.headers.get("Host") in validos
                and (origen is None or origen.removeprefix("http://") in validos))

    def do_GET(self):
        if not self._local():
            return self._json(403, {"error": "Acceso no permitido."})
        if self.path == "/":
            return self._responder(200, (BASE / "interfaz.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/lote":
            return self._json(200, self.server.lote.vista())
        if self.path == "/api/descarga":
            return self._responder(200, ("\ufeff" + self.server.lote.descarga()).encode(), "text/csv; charset=utf-8",
                                   {"Content-Disposition": 'attachment; filename="decisiones.csv"'})
        return self._json(404, {"error": "No existe."})

    def do_POST(self):
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if not 0 < largo <= MAX_CUERPO:
                return self._json(413, {"error": "El contenido está vacío o supera 5 MB."})
            # Leer antes de rechazar: en Windows, cerrar con datos sin leer corta la conexión.
            cuerpo = self.rfile.read(largo)
            if not self._local() or not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._json(403, {"error": "Acceso no permitido."})
            d = json.loads(cuerpo)
            lote = self.server.lote
            if self.path == "/api/texto":
                return self._json(200, {"clave": lote.agregar(str(d["texto"]))})
            if self.path == "/api/csv":
                return self._json(200, {"cargadas": lote.cargar(leer_texto_csv(str(d["contenido"])))})
            if self.path == "/api/decision":
                return self._json(200, lote.decidir(d["clave"], d["especialidad"], d["urgencia"]))
            return self._json(404, {"error": "No existe."})
        except ValueError as error:
            return self._json(400, {"error": str(error)})
        except (KeyError, TypeError, csv.Error):
            return self._json(400, {"error": "Solicitud o archivo con formato no válido."})
        except OSError:
            return self._json(500, {"error": "No se pudo guardar. Cierre decisiones.csv si está abierto."})


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # en Windows permitiría dos servidores en el mismo puerto


def crear_servidor(puerto: int, entrada: Path, ruta_decisiones: Path) -> Servidor:
    lote = Lote(ruta_decisiones)
    lote.cargar(leer_csv(entrada))
    servidor = Servidor(("127.0.0.1", puerto), Manejador)
    servidor.lote = lote
    return servidor


def main() -> None:
    p = argparse.ArgumentParser(description="Página local de revisión de derivaciones.")
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--entrada", type=Path, default=DATOS / "derivaciones.csv")
    p.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    a = p.parse_args()
    try:
        servidor = crear_servidor(a.puerto, a.entrada, SALIDA / "decisiones.csv")
    except OSError as error:
        raise SystemExit(f"No se pudo iniciar en el puerto {a.puerto}: {error}. Pruebe --puerto 8766.")
    url = f"http://127.0.0.1:{a.puerto}"
    print(f"Página en {url}  (Ctrl+C para cerrar)", flush=True)
    if not a.no_abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("Cerrado.")


if __name__ == "__main__":
    main()
