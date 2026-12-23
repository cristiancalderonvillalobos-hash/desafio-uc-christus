"""Ocultamiento de datos personales (R4). Se aplica ANTES de cualquier otro paso.

Criterio general: ante la duda se oculta, y si tras ocultar algo aún parece dato personal,
`hay_residuo_sensible` impide enviarlo a un servicio externo (falla hacia lo seguro).
Las palabras clínicas conocidas (lexico.py) nunca se toman por nombre, para no esconder
síntomas que el clasificador necesita ver.
"""
import re
import unicodedata

from lexico import AMBIGUOS, CONECTORES, NO_NOMBRE, NOMBRES, plegar

_MAYUS = "A-ZÁÉÍÓÚÜÑ"
_MINUS = "a-záéíóúüñ"
_LETRAS = _MAYUS + _MINUS
_INVISIBLES = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))  # no se ven, pero parten números

_MES = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)"
_DIA = r"(?:0?[1-9]|[12]\d|3[01])"
_MES_NUM = r"(?:0?[1-9]|1[0-2])"
_DIGITO_PALABRA = r"(?:cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve)"
_UNIDAD = rf"(?:\d|\b{_DIGITO_PALABRA}\b)"
# Palabra de un lugar o calle: "Los Aromos", "O'Higgins", "Maipú"; número: "1234", "N° 45B".
_LUGAR = rf"(?:(?:de|del|la|las|los)\s+)?[{_MAYUS}][{_LETRAS}'’-]*"
_NUMERO = r"(?:(?:n[°ºo]\.?|#)\s*)?\d+[A-Za-z]?"

_TIENE_LETRA = re.compile(r"[^\W\d_]")
# Secuencia de 7 o más cifras o palabras-cifra; solo es teléfono si trae al menos una palabra.
_TEL_PALABRAS = re.compile(rf"(?<!\w){_UNIDAD}(?:[\s,.-]*{_UNIDAD}){{6,}}(?!\w)", re.I)

# El orden importa: lo más específico primero; el teléfono (el más amplio) al final.
# El reemplazo puede ser una etiqueta o una función que decide qué hacer con cada coincidencia.
_PATRONES = [
    # La parte local se acota a 64 caracteres (límite del estándar): sin tope, un texto largo hace el análisis cuadrático.
    ("[CORREO]", re.compile(r"[\w.+-]{1,64}\s*@\s*[\w-]+(?:\s*\.\s*[\w-]+)+")),
    ("[URL]", re.compile(r"(?:https?://|www\.)\S+", re.I)),
    ("[USUARIO]", re.compile(r"(?<![\w@])@\w{3,}")),
    ("[RUT]", re.compile(r"(?<!\w)\d{1,2}(?:[.\s]?\d{3}){2}\s*[-‐–]\s*[\dkK](?!\w)")),
    ("[RUT]", re.compile(r"\bR\.?U\.?[TN]\.?\s*:?\s*\d[\d.\s-]{5,}[\dkK]\b", re.I)),
    # Ficha, folio, pasaporte... seguidos de un número ("la ficha del centro" no calza: no hay dígitos).
    ("[ID]", re.compile(r"\b(?:ficha|folio|historia\s+cl[ií]nica|pasaporte|c[eé]dula|dni)\b"
                        r"[\s.:#°ºNnoO-]{0,8}(?=[\w-]*\d)[\w-]+", re.I)),
    # Fechas completas: 12/03/1985, 12-03-85, 1985-03-12, 12 de marzo de 1985, 12 de marzo.
    ("[FECHA]", re.compile(rf"(?<!\d){_DIA}\s*[/.-]\s*{_MES_NUM}\s*[/.-]\s*(?:\d{{4}}|\d{{2}})(?!\d)")),
    ("[FECHA]", re.compile(rf"(?<!\d)\d{{4}}\s*[/.-]\s*{_MES_NUM}\s*[/.-]\s*{_DIA}(?!\d)")),
    ("[FECHA]", re.compile(rf"\b{_DIA}\s+(?:de\s+)?{_MES}(?:\s+(?:de|del)?\s*\d{{4}})?\b", re.I)),
    # Año de nacimiento suelto: "nació en 1985", "fecha de nacimiento: 1985", "f. nac. [FECHA]".
    ("[FECHA]", re.compile(r"\b(?:nacid[oa]|naci[oó]|fecha\s+de\s+nacimiento|f\.?\s*nac\.?|a[ñn]o\s+de\s+nacimiento)"
                           r"[^.;\n\d\[]{0,15}(?:\[FECHA\]|(?:19|20)\d{2})(?!\d)", re.I)),
    # Direcciones: tipo de vía + nombre/número; depto/block + número; "domicilio: ..."; "vive en <Lugar>".
    ("[DIRECCION]", re.compile(
        rf"(?i:\b(?:calle|avenida|avda|av|pasaje|psje|pje|camino|poblaci[oó]n|pobl|villa|condominio|parcela|"
        rf"block|depto|dpto|departamento)\b\.?)\s*[:,]?\s*(?:{_NUMERO}\s+)?{_LUGAR}"
        rf"(?:\s+(?:{_LUGAR}|{_NUMERO})){{0,6}}")),
    ("[DIRECCION]", re.compile(rf"(?i:\b(?:depto|dpto|departamento|block|torre)\b\.?)\s*{_NUMERO}")),
    ("[DIRECCION]", re.compile(r"\b(?:direcci[oó]n|domicilio)\s*:\s*[^.;\n]{3,80}", re.I)),
    ("[DIRECCION]", re.compile(rf"(?i:\b(?:vive|reside|domiciliad[oa]|ubicad[oa])\s+en\b)\s+{_LUGAR}"
                               rf"(?:\s+(?:{_LUGAR}|{_NUMERO})){{0,4}}")),
    # Teléfono dicho con palabras o mezclado ("nueve 5550 1506"): va antes del de solo dígitos para no partirlo.
    (lambda m: "[TELEFONO]" if _TIENE_LETRA.search(m.group()) else m.group(), _TEL_PALABRAS),
    # 7 o más dígitos con los separadores habituales (los teléfonos fijos tienen 7).
    ("[TELEFONO]", re.compile(r"(?<!\w)(?:\+\s?)?(?:\(\d{1,3}\)[\s.-]?)?\d(?:[\s.()-]?\d){6,}(?!\w)")),
]
# Rastros que, si sobreviven, bloquean el envío (versión más amplia que la que se oculta).
_FECHA_RESIDUAL = re.compile(rf"\b\d{{1,4}}\s*[/.-]\s*\d{{1,2}}\s*[/.-]\s*\d{{2,4}}\b|\b\d{{1,2}}\s+(?:de\s+)?{_MES}\b", re.I)
_DIGITOS_RESIDUALES = re.compile(r"\d(?:\D{0,2}\d){6,}")
_URL_RESIDUAL = re.compile(r"https?://|www\.", re.I)

# --- Nombres propios -------------------------------------------------------------------------
_TOKEN = re.compile(rf"\[[A-ZÁ_]+\]|[{_LETRAS}]+")
_ETIQUETA = re.compile(r"\[[A-ZÁ_]+\]")
_FRASE = re.compile(r"[^.!?;\n]+")
_UNION = re.compile(r"[ \t]+|-|['’]")  # lo que puede haber entre dos palabras de un mismo nombre
# Palabras que suelen introducir un nombre.
_MARCA = re.compile(r"(?:\bpaciente|\bsra?\.?|\bse[ñn]or[a]?|\bdo[ñn]a?|\bnombre(?:\s+completo)?|\bapoderad[oa]|"
                    r"\btutor[a]?|\bmadre|\bpadre|\bhij[oa]|\bespos[oa]|\bpareja|\bhermano|\bhermana|"
                    r"\bcuidador[a]?|\bcontacto|\bdra?\.?)\s*:?\s+$", re.I)
# Introductores inequívocos: lo que sigue es un nombre aunque esté en minúscula o sea desconocido.
_MARCA_FUERTE = re.compile(r"(?:\bnombre(?:\s+completo)?\s*:|\bsra?\.)\s*$", re.I)
_MAX_PALABRAS_MARCA_FUERTE = 4


def _limpiar(texto: str) -> str:
    """NFKC (junta tildes y pasa letras/dígitos de ancho completo a normales) y sin caracteres invisibles."""
    return unicodedata.normalize("NFKC", texto or "").translate(_INVISIBLES)


def _tipo(palabra: str, en_mayusculas: bool) -> str:
    """Qué papel puede tener una palabra dentro de un nombre.

    t etiqueta ya puesta · N nombre conocido · A nombre ambiguo con mayúscula · c conector (de, del...)
    C capitalizada desconocida · U desconocida en una frase TODA EN MAYÚSCULAS (no se puede saber)
    l minúscula desconocida · x palabra que no es nombre.
    """
    if palabra[0] == "[":
        return "t"
    f = plegar(palabra)
    mayuscula = palabra[0].isupper()
    if f in AMBIGUOS:
        return "A" if mayuscula else "x"
    if f in NOMBRES:
        return "N"
    if f in CONECTORES:
        return "c"
    if f in NO_NOMBRE or len(f) < 3:
        return "x"
    if mayuscula:
        if palabra.isupper() and len(palabra) <= 3:
            return "x"  # siglas cortas: HTA, ECG
        return "U" if en_mayusculas else "C"
    return "l"


def _frase_en_mayusculas(frase: str) -> bool:
    letras = [c for c in _ETIQUETA.sub("", frase) if c.isalpha()]
    return len(letras) >= 6 and sum(c.isupper() for c in letras) >= 0.8 * len(letras)


def _analizar(texto: str):
    """Palabras del texto, su tipo y si están en una frase toda en mayúsculas (donde la capitalización no informa)."""
    tokens = list(_TOKEN.finditer(texto))
    frases = [(m.end(), _frase_en_mayusculas(m.group())) for m in _FRASE.finditer(texto)]
    tipos, mayusculas, k = [], [], 0
    for t in tokens:
        while k < len(frases) and frases[k][0] <= t.start():
            k += 1
        en_mayusculas = k < len(frases) and frases[k][1]
        tipos.append(_tipo(t.group(), en_mayusculas))
        mayusculas.append(en_mayusculas)
    return tokens, tipos, mayusculas


def _inicio_de_frase(texto: str, pos: int) -> bool:
    previo = texto[:pos].rstrip(" \t")
    return not previo or previo[-1] in ".!?;:\n¿¡"


def _unidas(texto: str, a, b) -> bool:
    return _UNION.fullmatch(texto[a.end():b.start()]) is not None


def _ocultar_nombres(texto: str) -> str:
    tokens, tipos, mayusculas = _analizar(texto)
    n, tramos, i = len(tokens), [], 0
    while i < n:
        previo = texto[max(0, tokens[i].start() - 40):tokens[i].start()]
        fuerte = tipos[i] in "lU" and _MARCA_FUERTE.search(previo) is not None
        marca = _MARCA.search(previo) is not None
        if not (tipos[i] in "NCA" or fuerte or (tipos[i] == "U" and marca)):
            i += 1
            continue
        validos = "NCAU" + ("l" if fuerte else "")
        j, nombres = i, 1
        conocido, ambiguo = tipos[i] == "N", tipos[i] == "A"
        while not fuerte or nombres < _MAX_PALABRAS_MARCA_FUERTE:
            k = j + 1
            if k < n and tipos[k] in validos and _unidas(texto, tokens[j], tokens[k]):
                j = k
            elif (k + 1 < n and tipos[k] == "c" and tipos[k + 1] in validos
                  and _unidas(texto, tokens[j], tokens[k]) and _unidas(texto, tokens[k], tokens[k + 1])):
                j = k + 1
            else:
                break
            nombres += 1
            conocido |= tipos[j] == "N"
            ambiguo |= tipos[j] == "A"
        if mayusculas[i]:
            # Todo en mayúsculas: una palabra desconocida puede ser un síntoma. Solo se oculta lo seguro.
            ocultar = conocido or fuerte or (marca and (nombres >= 2 or ambiguo))
        else:
            suelta_a_mitad_de_frase = not _inicio_de_frase(texto, tokens[i].start())
            ocultar = conocido or fuerte or marca or nombres >= 2 or suelta_a_mitad_de_frase
        if ocultar:
            tramos.append((tokens[i].start(), tokens[j].end()))
        i = j + 1
    for ini, fin in reversed(tramos):
        texto = texto[:ini] + "[NOMBRE]" + texto[fin:]
    return texto


def anonimizar(texto: str) -> str:
    texto = _limpiar(texto)
    for marca, patron in _PATRONES:
        texto = patron.sub(marca, texto)
    return _ocultar_nombres(texto)


def _hay_nombre_residual(texto: str) -> bool:
    tokens, tipos, _ = _analizar(texto)
    return any(tipo in "NAU" or (tipo == "C" and not _inicio_de_frase(texto, t.start()))
               for t, tipo in zip(tokens, tipos))


def hay_residuo_sensible(texto: str) -> bool:
    """Control final antes de enviar a un servicio externo: si algo parece dato personal, no se envía.

    Es deliberadamente más desconfiado que `anonimizar`: marca cualquier arroba, 7 o más dígitos
    (aunque estén separados), números dichos con palabras, URL, fechas y cualquier nombre propio
    que quede (conocido, ambiguo con mayúscula, palabra capitalizada desconocida a mitad de frase,
    o palabra desconocida en una frase toda en mayúsculas).
    """
    t = _limpiar(texto)
    if "@" in t or _URL_RESIDUAL.search(t) or _DIGITOS_RESIDUALES.search(t) or _FECHA_RESIDUAL.search(t):
        return True
    if any(_TIENE_LETRA.search(m.group()) for m in _TEL_PALABRAS.finditer(t)):
        return True
    return _hay_nombre_residual(t)
