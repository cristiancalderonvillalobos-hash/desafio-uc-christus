"""Regla simple de comparación (R5) y respaldo (R6): palabras clave tomadas de la guía.

A propósito NO entiende negaciones ni contexto: es el punto de comparación.
"""
from reglas import CAR, DER, GAS, MEN, OTR, TRA, PREFERENTE, REGULAR, URGENTE, Resultado, normalizar

_URGENTES = ("dolor de pecho", "dolor toracico", "desmayo", "sangrado", "sangre", "perdida de fuerza",
             "fractura expuesta", "suicid", "ampollas", "fiebre")
_PREFERENTES = ("persistente", "progresiva", "baja de peso", "cambio", "hipertension", "dolor")
_ESPECIALIDAD = (
    (CAR, ("pecho", "toracico", "hipertension", "palpitaciones", "cardiaco", "desmayo")),
    (TRA, ("rodilla", "hombro", "lumbar", "fractura", "esguince", "codo", "talon")),
    (DER, ("lunar", "acne", "dermatitis", "psoriasis", "verrugas", "erupcion")),
    (GAS, ("abdominal", "reflujo", "colon", "tragar", "vomitos", "deposiciones")),
    (MEN, ("animo", "angustia", "depresion", "estres", "suicid")),
)


def clasificar_simple(texto: str) -> Resultado:
    norm = normalizar(texto)
    esp = next((e for e, claves in _ESPECIALIDAD if any(c in norm for c in claves)), OTR)
    for urgencia, claves in ((URGENTE, _URGENTES), (PREFERENTE, _PREFERENTES)):
        clave = next((c for c in claves if c in norm), None)
        if clave:
            i = norm.index(clave)
            explicacion = f"Regla simple: el texto contiene «{texto[i:i + len(clave)]}»."
            return Resultado(esp, urgencia, explicacion, "baja", urgencia == URGENTE, origen="regla_simple")
    cita = " ".join(texto.split()[:8])
    explicacion = (f"Regla simple: sin palabras de alarma en «{cita}»." if cita
                   else "Regla simple: el texto está vacío.")
    return Resultado(esp, REGULAR, explicacion, "baja", False, origen="regla_simple")
