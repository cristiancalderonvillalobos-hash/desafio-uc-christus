"""Clasificador local por reglas, derivadas de guia_urgencia.md.

Principio: Regular o Preferente solo se proponen cuando TODO el contenido clínico se
entiende. Cualquier palabra no reconocida manda el caso a revisión humana.
"""
import re
import unicodedata
from dataclasses import dataclass, field

ESPECIALIDADES = ("Cardiología", "Traumatología", "Dermatología",
                  "Gastroenterología", "Salud mental", "Otra")
URGENTE, PREFERENTE, REGULAR, REVISION = "Urgente", "Preferente", "Regular", "Revisión humana"
CAR, TRA, DER, GAS, MEN, OTR = ESPECIALIDADES


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, conservando el largo para poder citar el texto original."""
    return "".join(unicodedata.normalize("NFKD", c)[0].lower()[:1] or c for c in texto)


# Frases administrativas: solo se descartan si la oración COMPLETA coincide.
_ADMINISTRATIVAS = [re.compile(p) for p in (
    r"derivacion desde atencion primaria",
    r"derivacion emitida por el equipo de atencion primaria tras la evaluacion en consulta",
    r"vive con su familia y trabaja en jornada completa",
    r"toma sus medicamentos habituales segun indicacion y asiste a sus controles",
    r"no tiene alergias conocidas a medicamentos",
    r"se solicita evaluacion por el especialista segun los criterios de la red",
    r"se entregaron indicaciones generales y se explico el motivo de la derivacion",
    r"se conversó con la persona y acepta la derivacion".replace("ó", "o"),
    r"se adjuntan los examenes de laboratorio recientes, sin otros hallazgos relevantes para esta consulta",
    r"se registran peso y talla en la ficha del centro",
    r"paciente en control en el centro de salud familiar desde hace varios anos",
    r"la persona prefiere ser contactada por el centro para coordinar la hora",
    r"cuenta con red de apoyo familiar y puede asistir a una cita en horario de tarde",
    r"(paciente \[nombre\], )?telefono \[telefono\]",
    r"contacto del paciente: \[telefono\]",
    r"escribir a \[correo\]",
    r"rut \[rut\]",
)]


@dataclass(frozen=True)
class Senal:
    nivel: str            # "urgente" | "sospecha" | "preferente" | "regular"
    especialidad: str
    patrones: tuple       # deben aparecer todos en el texto clínico
    alarma: bool = False  # en preferentes: además va a la cola de revisión
    contexto: frozenset = frozenset()  # palabras que solo se aceptan junto a esta señal


def _s(nivel, esp, *patrones, alarma=False, contexto=""):
    return Senal(nivel, esp, tuple(re.compile(p) for p in patrones), alarma, frozenset(contexto.split()))


_PECHO = r"(dolor|opresion|presion)( \w+)? (en el |de |del )?(pecho|toracic\w*|precordial)"
_DESMAYO = r"(desmay\w+|sincope|perdida de (la )?(conciencia|conocimiento)|perdio el conocimiento)"
_PALPITA = r"(palpitaci\w+|corazon (muy )?acelerado|taquicardia)"
_SUICIDIO = r"(suicid\w+|quitarse la vida|matarse|acabar con su vida|no (quiere )?seguir viviendo)"
_FUERZA = r"(perdida de fuerza|no (puede|logra) mover)"
_ESFINTER = r"(orina\b|orinar|se orina|esfinter\w*|incontinencia|defecar)"

SENALES = [
    # Urgente (guía: riesgo vital o daño grave en horas o días)
    _s("urgente", CAR, _PECHO, r"(opresiv\w+|en reposo|sudor\w*|nausea\w*|irradia\w+|falta de aire)"),
    _s("urgente", CAR, r"opresion (en el |de |del )?(pecho|toracica)"),
    _s("urgente", CAR, _DESMAYO, _PALPITA),
    _s("urgente", GAS, r"(vomit\w+( \w+)? (con )?sangre|hematemesis)"),
    _s("urgente", GAS, r"(deposiciones negras|melena|heces negras|sangr(e|ado)( \w+)? (en las deposiciones|digestivo|rectal))"),
    _s("urgente", TRA, r"(fractura expuesta|(se ve )?el hueso a traves de la piel)"),
    _s("urgente", TRA, _FUERZA, _ESFINTER),
    _s("urgente", MEN, _SUICIDIO, r"(\bplan\b|planific\w+|guardo pastillas|junto pastillas)"),
    _s("urgente", DER, r"(erupcion|manchas|lesiones)", r"(fiebre|temperatura de (39|40))",
       r"(ampollas|llagas)( \w+){0,3} (boca|labios|ojos|mucosas|genitales)"),
    # Sospecha: una parte del cuadro urgente. Va a revisión humana.
    _s("sospecha", CAR, _PECHO), _s("sospecha", CAR, _DESMAYO),
    _s("sospecha", CAR, r"(molestias?) (en el |de |del )?pecho"),
    _s("sospecha", MEN, _SUICIDIO), _s("sospecha", MEN, r"(hacerse dano|desaparecer)"),
    _s("sospecha", TRA, _FUERZA), _s("sospecha", DER, r"ampollas"),
    _s("sospecha", OTR, r"\bfiebre\b"), _s("sospecha", OTR, r"\bsangr(e|ado)\b"),
    _s("sospecha", OTR, r"(no (puede|logra) (hablar|respirar)|falta de aire|labios morados|boca torcida)"),
    _s("sospecha", OTR, r"(el peor de su vida|subit\w+|intens\w+)"),
    _s("sospecha", CAR, r"\b(1[89]\d|2\d\d)/\d{2,3}\b"),
    _s("sospecha", GAS, r"hemoglobina baja"),
    # Preferente (limita la vida diaria o cambia con rapidez)
    _s("preferente", GAS, r"dificultad progresiva para tragar( alimentos solidos)?", alarma=True),
    _s("preferente", GAS, r"baja de peso( de \d+ kg)?( sin causa)?", alarma=True),
    _s("preferente", GAS, r"dolor abdominal recurrente"),
    _s("preferente", DER, r"lunar que cambi\w+( de color)?( y de bordes)?", alarma=True),
    _s("preferente", DER, r"psoriasis extensa", r"no responde al tratamiento( topico)?", contexto="afecta manos"),
    _s("preferente", CAR, r"hipertension que no baja( con dos farmacos)?|hipertension sin control", alarma=True, contexto="cifras en los"),
    _s("preferente", CAR, r"soplo cardiaco nuevo( en el control)?", alarma=True, contexto="ecocardiograma"),
    _s("preferente", CAR, r"palpitaciones frecuentes", contexto="electrocardiograma extrasistoles"),
    _s("preferente", TRA, r"dolor de (hombro|rodilla|cadera|muneca|codo|espalda) persistente", r"limita( el trabajo)?(, sin mejoria tras \w+ semanas de kinesiologia)?"),
    _s("preferente", TRA, r"dolor de rodilla( derecha| izquierda)? con bloqueo", contexto="al caminar tras torsion resonancia sugiere lesion menisco"),
    _s("preferente", TRA, r"dolor lumbar con irradiacion a la pierna"),
    _s("preferente", MEN, r"animo bajo", r"dificultad para trabajar", contexto="poco sueno"),
    _s("preferente", MEN, r"crisis de angustia( cada semana)?", contexto="temor salir casa"),
    _s("preferente", OTR, r"perdida progresiva de la audicion", alarma=True, contexto="mareos zumbido oido izquierdo derecho"),
    _s("preferente", OTR, r"bocio que crecio", alarma=True, contexto="dificultad tragar"),
    # Regular (condición estable, tamizaje, certificado, molestia leve)
    _s("regular", CAR, r"control( anual)?( de paciente con)?( de)? hipertension bien controlada"),
    _s("regular", CAR, r"control de rutina por antecedente familiar"),
    _s("regular", CAR, r"certificado( \w+)? (de aptitud )?para (actividad fisica|inscribirse en un gimnasio)"),
    _s("regular", GAS, r"reflujo ocasional( que mejora con la dieta)?"),
    _s("regular", GAS, r"control de colon irritable estable"),
    _s("regular", GAS, r"colonoscopia de tamizaje( a los \d+ anos)?"),
    _s("regular", TRA, r"control posoperatorio de rodilla a los \w+ meses", r"buena movilidad"),
    _s("regular", TRA, r"molestia leve de codo por trabajo con computador, mejora con reposo"),
    _s("regular", TRA, r"dolor de talon al caminar( desde hace meses)?", r"plantillas"),
    _s("regular", TRA, r"esguince de tobillo", r"camina con apoyo y mejora"),
    _s("regular", DER, r"acne leve"), _s("regular", DER, r"verrugas en las manos"),
    _s("regular", DER, r"control de dermatitis atopica estable( con crema)?"),
    _s("regular", MEN, r"control de depresion estable( con tratamiento)?"),
    _s("regular", MEN, r"estres laboral leve", r"tecnicas de manejo"),
    _s("regular", OTR, r"rinitis alergica estacional"),
    _s("regular", OTR, r"miopia( y control de la vista)?"),
    _s("regular", OTR, r"control anual de colesterol elevado"),
]

# Lo único que puede descartarse por una negación. "sin ganas de vivir" NO está aquí a propósito.
_SINTOMA = (
    r"(dolor( de pecho| toracico| en el pecho)?|falta de aire|palpitaciones|desmayos?|sangrado|vomitos|"
    r"baja de peso|fiebre|sintomas|ideas de (hacerse dano|suicidio)|brotes( recientes)?|cambios( recientes)?|"
    r"deformidad( visible)?|perdida de fuerza|otros sintomas)"
)
_NEGACION = re.compile(rf"\b(sin|niega|ni|no presenta|no refiere|no tiene)\s+{_SINTOMA}")

# Palabras que no aportan riesgo y pueden sobrar tras reconocer las señales.
_NEUTRAS = set("""
a al anos ahora aun aunque bien centro con consulta consultar contacto control controles de del derivar desde dias el en es
esta estable este evaluacion evaluar examen favor gustaria hace la las le leve lo los mas medicina interna mes meses
necesita o paciente para persona pide por que quiere reciente rutina se semana semanas siente solicita solicitado su sus
tratamiento trabajo ultimos un una unos unas uno dos tres cuatro cinco seis siete ocho y inmunologia oftalmologia endocrinologia otorrinolaringologia
""".split())
# Con estas condiciones, "sin ..." describe la gravedad y no niega un síntoma.
_NO_ES_NEGACION = re.compile(r"sin (mejoria tras|control\b)")

_DERIVA_A_OTRA = re.compile(r"derivar a (inmunologia|oftalmologia|endocrinologia|otorrinolaringologia|medicina interna)")


@dataclass
class Resultado:
    especialidad: str
    urgencia: str
    explicacion: str
    confianza: str
    requiere_revision: bool
    motivos: list = field(default_factory=list)
    prioridad_cola: int = 9  # 1 urgente, 2 dudoso, 3 preferente con señal, 9 sin cola
    origen: str = "reglas"


def oraciones_clinicas(texto: str) -> list:
    partes = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", texto) if p.strip()]
    return [p for p in partes
            if not any(a.fullmatch(normalizar(p).strip(" .")) for a in _ADMINISTRATIVAS)]


def _cita(fragmento: str, max_palabras: int = 12) -> str:
    return " ".join(fragmento.strip(" .,;:").split()[:max_palabras])


def clasificar(texto_anonimo: str) -> Resultado:
    clinico = " ".join(oraciones_clinicas(texto_anonimo))
    norm = normalizar(clinico)
    if not re.search(r"[a-z]{3}", norm):
        return Resultado(OTR, REVISION, "Revisión humana: el texto no contiene datos clínicos que citar.",
                         "baja", True, ["Texto vacío o sin contenido clínico"], 2)

    # 1. Borrar síntomas negados (conservando posiciones).
    sin_negados = list(norm)
    for m in _NEGACION.finditer(norm):
        if not _NO_ES_NEGACION.match(norm, m.start()):
            sin_negados[m.start():m.end()] = " " * (m.end() - m.start())
    sin_negados = "".join(sin_negados)

    # 2. Buscar señales en lo afirmado.
    halladas = []  # (senal, coincidencias)
    for s in SENALES:
        ms = [p.search(sin_negados) for p in s.patrones]
        if all(ms):
            halladas.append((s, ms))

    # 3. ¿Queda contenido que no se entendió?
    resto = list(sin_negados)
    for s, ms in halladas:
        if s.nivel in ("preferente", "regular"):
            for p in s.patrones:
                for m in p.finditer(sin_negados):
                    resto[m.start():m.end()] = " " * (m.end() - m.start())
    resto = re.sub(r"\[(telefono|correo|rut)\]", " ", "".join(resto))
    permitidas = _NEUTRAS.union(*(s.contexto for s, _ in halladas))
    desconocidas = [w for w in re.findall(r"\w+", resto) if not w.isdigit() and w not in permitidas]

    def de(nivel):
        return [(s, ms) for s, ms in halladas if s.nivel == nivel]

    urgentes, sospechas, preferentes, regulares = map(de, ("urgente", "sospecha", "preferente", "regular"))

    def cita_de(item):
        m = item[1][0]
        return _cita(clinico[m.start():m.end()])

    otra_por_texto = _DERIVA_A_OTRA.search(sin_negados)

    def especialidad(principales):
        if principales and principales[0][0].nivel == "urgente":
            return principales[0][0].especialidad
        if otra_por_texto:
            return OTR
        return principales[0][0].especialidad if principales else OTR

    if urgentes:
        esp = especialidad(urgentes)
        # Se citan todas las partes del cuadro que activaron la urgencia, en el orden del texto.
        tramos = sorted({(m.start(), m.end()) for m in urgentes[0][1]})
        citas = ", ".join(f"«{_cita(clinico[a:b], 6)}»" for a, b in tramos)
        return Resultado(esp, URGENTE,
                         f"Urgente por {citas}: riesgo según la guía. Requiere revisión médica.",
                         "alta", True, ["Señal de alarma: " + citas], 1)

    principales = preferentes or regulares
    if sospechas or desconocidas or not principales:
        motivos = []
        if sospechas:
            motivos.append("Posible señal de alarma: " + "; ".join(sorted({cita_de(s) for s in sospechas})))
        if desconocidas:
            motivos.append("Contenido no reconocido: " + ", ".join(desconocidas[:8]))
        if not principales and not sospechas:
            motivos.append("Sin criterio claro de la guía")
        foco = sospechas or principales
        if sospechas:
            cita, razon = cita_de(sospechas[0]), "puede ser señal de alarma"
        else:
            cita, razon = _cita(clinico, 10), "hay información que las reglas no reconocen"
        esp = especialidad([p for p in foco if p[0].especialidad != OTR] or principales)
        return Resultado(esp, REVISION, f"Revisión humana: «{cita}»; {razon}.", "baja", True, motivos, 2)

    esp = especialidad(principales)
    varias = len({s.especialidad for s, _ in principales} - {OTR}) > 1 and not otra_por_texto
    if preferentes:
        alarma = any(s.alarma for s, _ in preferentes)
        motivos = ["Señal a vigilar: " + cita_de(preferentes[0])] if alarma else []
        if varias:
            motivos.append("Señales de más de una especialidad")
        return Resultado(esp, PREFERENTE,
                         f"Preferente: «{cita_de(preferentes[0])}» limita o cambia, sin riesgo inmediato reconocido.",
                         "media", bool(motivos), motivos, 3 if motivos else 9)
    motivos = ["Señales de más de una especialidad"] if varias else []
    return Resultado(esp, REGULAR,
                     f"Regular: «{cita_de(regulares[0])}», sin señales de alarma afirmadas.",
                     "media" if varias else "alta", varias, motivos, 3 if varias else 9)
