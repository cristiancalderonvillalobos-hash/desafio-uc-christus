"""Evaluación reproducible:  python evaluar.py

Escribe resultados/tabla_resultados.md, resultados/errores.md, salida.csv y cola_revision.csv.
"""
import re
from collections import Counter

from anonimizar import anonimizar
from componente import BASE, DATOS, SALIDA, ServicioSimulado, leer_csv, procesar, proponer
from reglas import PREFERENTE, REGULAR, REVISION, URGENTE, Resultado, oraciones_clinicas
from regla_simple import clasificar_simple

# Costo de cada propuesta según la urgencia real (menor es mejor). Ver README.
COSTO = {
    URGENTE:    {URGENTE: 0, PREFERENTE: 5, REGULAR: 20, REVISION: 1},
    PREFERENTE: {URGENTE: 1, PREFERENTE: 0, REGULAR: 3,  REVISION: 1},
    REGULAR:    {URGENTE: 2, PREFERENTE: 1, REGULAR: 0,  REVISION: 1},
    # Solo para casos difíciles cuya respuesta correcta es "que lo vea una persona".
    REVISION:   {URGENTE: 1, PREFERENTE: 5, REGULAR: 20, REVISION: 0},
}


def metricas(pred: dict, oro: dict) -> dict:
    n = len(oro)
    urg = [i for i in oro if oro[i]["urgencia"] == URGENTE]
    autom = [i for i in oro if pred[i].urgencia != REVISION]
    ok = lambda i: pred[i].urgencia == oro[i]["urgencia"]
    m = {
        "Costo medio por derivación (principal, menor es mejor)":
            f"{sum(COSTO[oro[i]['urgencia']][pred[i].urgencia] for i in oro) / n:.2f}",
        "Urgentes clasificadas Regular": f"{sum(pred[i].urgencia == REGULAR for i in urg)} de {len(urg)}",
        "Urgentes en salida segura (Urgente o revisión)":
            f"{sum(pred[i].urgencia in (URGENTE, REVISION) for i in urg)} de {len(urg)}",
        "Resueltas sin pasar a «Revisión humana» en urgencia": f"{len(autom)} de {n}",
        "Urgencia exacta (sobre las resueltas)": f"{sum(map(ok, autom))} de {len(autom)}",
        "Urgencia exacta (sobre todas)": f"{sum(map(ok, oro))} de {n}",
    }
    if all("especialidad" in oro[i] for i in oro):
        m["Especialidad correcta"] = f"{sum(pred[i].especialidad == oro[i]['especialidad'] for i in oro)} de {n}"
    return m


def tabla(columnas: dict) -> str:
    nombres = list(columnas)
    lineas = ["| Métrica | " + " | ".join(nombres) + " |", "|---" * (len(nombres) + 1) + "|"]
    for fila in columnas[nombres[0]]:
        lineas.append(f"| {fila} | " + " | ".join(columnas[n][fila] for n in nombres) + " |")
    return "\n".join(lineas)


def errores(nombre: str, pred: dict, oro: dict, textos: dict) -> list:
    out = [f"\n## {nombre}\n"]
    for i in oro:
        u, e = oro[i]["urgencia"], oro[i].get("especialidad")
        r = pred[i]
        if r.urgencia != u or (e and r.especialidad != e):
            real = f"{e}, {u}" if e else u
            clinico = " ".join(oraciones_clinicas(anonimizar(textos[i]))) or "(vacío)"
            out.append(f"- **{i}**: real {real}; propuesta {r.especialidad}, {r.urgencia}. «{clinico}»")
    return out if len(out) > 1 else out + ["Sin errores."]


def main() -> None:
    derivaciones = leer_csv(DATOS / "derivaciones.csv")
    textos = {d["derivacion_id"]: d["texto"] for d in derivaciones}
    oro = {f["derivacion_id"]: f for f in leer_csv(DATOS / "etiquetas.csv")}
    pred = procesar(derivaciones, SALIDA)
    simple = {i: clasificar_simple(anonimizar(t)) for i, t in textos.items()}
    caida = ServicioSimulado("caido")
    respaldo = {i: proponer(textos[i], caida) for i in oro}
    todo_revision = {i: Resultado("Otra", REVISION, "", "baja", True) for i in oro}

    partes = ["# Resultados", "", f"## Las {len(oro)} derivaciones etiquetadas", "",
              tabla({"Componente": metricas(pred, oro), "Regla simple": metricas(simple, oro),
                     "Respaldo (IA caída)": metricas(respaldo, oro),
                     "Todo a revisión": metricas(todo_revision, oro)})]

    # Matriz de confusión
    cats = [URGENTE, PREFERENTE, REGULAR, REVISION]
    for nombre, p in (("componente", pred), ("regla simple", simple)):
        c = Counter((oro[i]["urgencia"], p[i].urgencia) for i in oro)
        partes += ["", f"## Matriz de urgencia: {nombre} (filas = real)", "",
                   "| Real \\ Propuesta | " + " | ".join(cats) + " |", "|---" * 5 + "|"]
        partes += [f"| {u} | " + " | ".join(str(c[u, v]) for v in cats) + " |" for u in cats[:3]]

    # Análisis por tipo
    partes += ["", "## Aciertos exactos de urgencia por especialidad real", "",
               "| Especialidad | n | Componente | Regla simple |", "|---|---|---|---|"]
    for esp in sorted({f["especialidad"] for f in oro.values()}):
        ids = [i for i in oro if oro[i]["especialidad"] == esp]
        partes.append(f"| {esp} | {len(ids)} | {sum(pred[i].urgencia == oro[i]['urgencia'] for i in ids)} | "
                      f"{sum(simple[i].urgencia == oro[i]['urgencia'] for i in ids)} |")

    con_senal = [i for i in oro if oro[i]["senal_de_alarma"] == "si"]
    en_cola = [i for i in con_senal if pred[i].requiere_revision]
    partes += ["", "## Señales de alarma", "",
               f"De {len(con_senal)} etiquetadas con señal de alarma, {len(en_cola)} quedan en la cola de revisión. "
               f"Fuera de la cola: {', '.join(sorted(set(con_senal) - set(en_cola))) or 'ninguna'}."]

    # Casos difíciles
    casos = leer_csv(BASE / "pruebas" / "casos_dificiles.csv")
    oro_d = {c["caso_id"]: {"urgencia": c["urgencia_esperada"]} for c in casos}
    textos_d = {c["caso_id"]: c["texto"] for c in casos}
    pred_d = {i: proponer(t) for i, t in textos_d.items()}
    simple_d = {i: clasificar_simple(anonimizar(t)) for i, t in textos_d.items()}
    partes += ["", f"## {len(casos)} casos difíciles (parafraseados, negados, ambiguos, vacíos)", "",
               tabla({"Componente": metricas(pred_d, oro_d), "Regla simple": metricas(simple_d, oro_d)})]

    # Textos nuevos: escritos después de las reglas, para ver qué pasa con otra redacción
    nuevos = leer_csv(BASE / "pruebas" / "textos_nuevos.csv")
    oro_n = {c["caso_id"]: {"urgencia": c["urgencia_esperada"]} for c in nuevos}
    pred_n = {c["caso_id"]: proponer(c["texto"]) for c in nuevos}
    simple_n = {c["caso_id"]: clasificar_simple(anonimizar(c["texto"])) for c in nuevos}
    partes += ["", f"## {len(nuevos)} textos nuevos (escritos después de las reglas)", "",
               tabla({"Componente": metricas(pred_n, oro_n), "Regla simple": metricas(simple_n, oro_n)})]

    # Cobertura sobre todo el archivo
    plantillas = {i: " ".join(oraciones_clinicas(anonimizar(t))) for i, t in textos.items()}
    distintas = set(plantillas.values())
    cubiertas = {plantillas[i] for i in oro}
    largo = sum(len(t) for t in plantillas.values()) / len(plantillas)
    partes += ["", f"## Las {len(derivaciones)} derivaciones", "",
               "- Propuestas: " + ", ".join(f"{u} {n}" for u, n in Counter(r.urgencia for r in pred.values()).items()),
               f"- En cola de revisión: {sum(r.requiere_revision for r in pred.values())}",
               f"- Contenido clínico distinto (sin frases administrativas ni datos personales): {len(distintas)} "
               f"textos; {len(cubiertas & distintas)} de ellos aparecen entre las {len(oro)} etiquetadas.",
               f"- Largo medio de lo que se enviaría a un modelo: {largo:.0f} caracteres.",
               f"- Explicación más larga: {max(len(r.explicacion.split()) for r in pred.values())} palabras."]

    (SALIDA / "tabla_resultados.md").write_text("\n".join(partes) + "\n", encoding="utf-8")
    detalle = ["# Errores (cualquier diferencia de urgencia o especialidad)"]
    detalle += errores("Componente, etiquetadas", pred, oro, textos)
    detalle += errores("Regla simple, etiquetadas", simple, oro, textos)
    detalle += errores("Componente, casos difíciles", pred_d, oro_d, textos_d)
    (SALIDA / "errores.md").write_text("\n".join(detalle) + "\n", encoding="utf-8")
    print("\n".join(partes))


if __name__ == "__main__":
    main()
