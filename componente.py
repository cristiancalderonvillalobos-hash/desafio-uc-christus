"""Componente de derivaciones: anonimiza, propone y marca para revisión humana (R7: solo propone).

Uso:
    python componente.py                               # las 120, reglas locales
    python componente.py --motor ia-caida              # demuestra el respaldo (CA4)
    python componente.py --texto "Vómitos con sangre"  # una derivación
"""
import argparse
import csv
import json
import re
import threading
from dataclasses import replace
from pathlib import Path

from anonimizar import anonimizar, hay_residuo_sensible
from reglas import (ESPECIALIDADES, PREFERENTE, REGULAR, REVISION, URGENTE, Resultado,
                    clasificar, normalizar, oraciones_clinicas)
from regla_simple import clasificar_simple

BASE = Path(__file__).resolve().parent
# Los datos vienen dentro de esta carpeta; si no están, se buscan en la carpeta de arriba.
DATOS = BASE if (BASE / "derivaciones.csv").exists() else BASE.parent
SALIDA = BASE / "resultados"
COLUMNAS = ["derivacion_id", "especialidad", "urgencia", "explicacion", "confianza"]
_ORDEN = {REGULAR: 0, PREFERENTE: 1, URGENTE: 3, REVISION: 2}


class ServicioSimulado:
    """Imita un modelo externo. No llama a ninguna red; guarda lo que habría recibido.

    Modos: "ok" (responde con las reglas locales), "caido", "lento", "invalido".
    Para un modelo real basta un objeto con el método proponer(texto) -> dict.
    """

    def __init__(self, modo: str = "ok", respuesta: dict | None = None):
        self.modo, self.respuesta, self.enviados = modo, respuesta, []

    def proponer(self, texto: str) -> dict:
        self.enviados.append(texto)
        if self.modo == "caido":
            raise ConnectionError("servicio de IA no disponible")
        if self.modo == "lento":
            threading.Event().wait(5)
        if self.modo == "invalido":
            return {"urgencia": "Quizás"}
        if self.respuesta:
            return self.respuesta
        r = clasificar(texto)
        return {"especialidad": r.especialidad, "urgencia": r.urgencia, "explicacion": r.explicacion}


def _llamar(servicio, texto: str, timeout: float) -> dict:
    caja = {}

    def tarea():
        try:
            caja["ok"] = servicio.proponer(texto)
        except Exception as error:  # cualquier falla del proveedor activa el respaldo
            caja["error"] = error

    hilo = threading.Thread(target=tarea, daemon=True)
    hilo.start()
    hilo.join(timeout)
    if "ok" not in caja:
        raise ConnectionError(str(caja.get("error", "sin respuesta a tiempo")))
    r = caja["ok"]
    if (not isinstance(r, dict) or r.get("especialidad") not in ESPECIALIDADES
            or r.get("urgencia") not in _ORDEN or not isinstance(r.get("explicacion"), str)
            or not 0 < len(r["explicacion"].split()) <= 30):
        raise ConnectionError("respuesta inválida del servicio")
    return r


def _red_de_seguridad(base: Resultado, guardia: Resultado) -> Resultado:
    """Las reglas locales solo pueden SUBIR la cautela de la propuesta externa o de respaldo."""
    if guardia.urgencia == URGENTE:
        return replace(guardia, origen=base.origen)
    if base.urgencia == URGENTE:
        return replace(base, requiere_revision=True, prioridad_cola=1,
                       motivos=base.motivos or ["El servicio propone Urgente"])
    if base.urgencia == guardia.urgencia:
        return replace(base, requiere_revision=base.requiere_revision or guardia.requiere_revision,
                       motivos=guardia.motivos, prioridad_cola=guardia.prioridad_cola)
    motivo = f"Desacuerdo: {base.origen} propone {base.urgencia}, reglas locales {guardia.urgencia}"
    explicacion = base.explicacion
    if guardia.urgencia == REVISION:
        explicacion = guardia.explicacion
    elif base.urgencia != REVISION:
        explicacion = guardia.explicacion.split(":", 1)[-1].strip()
        explicacion = f"Revisión humana por desacuerdo entre métodos; {explicacion}"
        explicacion = " ".join(explicacion.split()[:30])
    return replace(base, urgencia=REVISION, explicacion=explicacion, confianza="baja",
                   requiere_revision=True, motivos=[motivo, *guardia.motivos], prioridad_cola=2)


def proponer(texto: str, servicio=None, timeout: float = 2.0) -> Resultado:
    anonimo = anonimizar(texto)
    guardia = clasificar(anonimo)
    if servicio is None:
        return guardia

    # Al servicio externo solo va lo clínico, ya anonimizado.
    envio = " ".join(oraciones_clinicas(anonimo))
    if not envio or hay_residuo_sensible(envio):
        return replace(guardia, motivos=[*guardia.motivos, "No se envió al servicio externo"])
    try:
        r = _llamar(servicio, envio, timeout)
    except ConnectionError as error:
        respaldo = clasificar_simple(envio)
        final = _red_de_seguridad(respaldo, guardia)
        return replace(final, origen="respaldo_regla_simple",
                       explicacion=_marcar_respaldo(final.explicacion),
                       motivos=[*final.motivos, f"Respaldo: {error}"])
    # CA3: si la explicación externa no cita el texto, se usa la de las reglas locales.
    citas = re.findall(r"«(.+?)»", r["explicacion"])
    cita_ok = citas and all(normalizar(c) in normalizar(envio) for c in citas)
    explicacion = anonimizar(r["explicacion"]) if cita_ok else guardia.explicacion
    externo = Resultado(r["especialidad"], r["urgencia"], explicacion, "media",
                        r["urgencia"] in (URGENTE, REVISION), origen="servicio_ia")
    return _red_de_seguridad(externo, guardia)


def _marcar_respaldo(explicacion: str) -> str:
    return " ".join(f"[Respaldo] {explicacion}".split()[:30])


def leer_csv(ruta: Path) -> list:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def escribir_csv(ruta: Path, columnas: list, filas: list) -> None:
    ruta.parent.mkdir(exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)


def procesar(derivaciones: list, carpeta: Path = SALIDA, servicio=None) -> dict:
    salida, cola, resultados = [], [], {}
    for d in derivaciones:
        r = proponer(d["texto"], servicio)
        ident = d["derivacion_id"]
        resultados[ident] = r
        salida.append({"derivacion_id": ident, "especialidad": r.especialidad, "urgencia": r.urgencia,
                       "explicacion": r.explicacion, "confianza": r.confianza})
        if r.requiere_revision:
            cola.append({"prioridad": r.prioridad_cola, "derivacion_id": ident,
                         "especialidad_propuesta": r.especialidad, "urgencia_propuesta": r.urgencia,
                         "motivo_revision": " | ".join(r.motivos), "origen": r.origen,
                         "texto_anonimizado": anonimizar(d["texto"]), "decision_medico": ""})
    cola.sort(key=lambda f: (f["prioridad"], f["derivacion_id"]))
    escribir_csv(carpeta / "salida.csv", COLUMNAS, salida)
    escribir_csv(carpeta / "cola_revision.csv",
                 ["prioridad", "derivacion_id", "especialidad_propuesta", "urgencia_propuesta",
                  "motivo_revision", "origen", "texto_anonimizado", "decision_medico"], cola)
    return resultados


def main() -> None:
    p = argparse.ArgumentParser(description="Propone especialidad y urgencia. La decisión es de una persona.")
    p.add_argument("--entrada", type=Path, default=DATOS / "derivaciones.csv")
    p.add_argument("--salida", type=Path, default=SALIDA)
    p.add_argument("--texto", help="clasificar un solo texto")
    p.add_argument("--motor", choices=["reglas", "ia-simulada", "ia-caida"], default="reglas")
    a = p.parse_args()
    servicio = {"reglas": None, "ia-simulada": ServicioSimulado("ok"),
                "ia-caida": ServicioSimulado("caido")}[a.motor]
    if a.texto is not None:
        r = proponer(a.texto, servicio)
        print(json.dumps(r.__dict__, ensure_ascii=False, indent=2))
        return
    resultados = procesar(leer_csv(a.entrada), a.salida, servicio)
    conteo = {u: sum(r.urgencia == u for r in resultados.values()) for u in _ORDEN}
    en_cola = sum(r.requiere_revision for r in resultados.values())
    print(f"{len(resultados)} derivaciones: {conteo}; en cola de revisión: {en_cola}")
    print(f"Escrito en {a.salida}")


if __name__ == "__main__":
    main()
