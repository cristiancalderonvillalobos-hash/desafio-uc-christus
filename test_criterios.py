"""Pruebas de los criterios de aceptación:  python -m unittest -v test_criterios"""
import re
import tempfile
import unittest
from pathlib import Path

from anonimizar import anonimizar, hay_residuo_sensible
from componente import BASE, DATOS, ServicioSimulado, leer_csv, procesar, proponer
from reglas import ESPECIALIDADES, REGULAR, REVISION, URGENTE, clasificar, normalizar
from regla_simple import clasificar_simple

DERIVACIONES = leer_csv(DATOS / "derivaciones.csv")
TEXTOS = {d["derivacion_id"]: d["texto"] for d in DERIVACIONES}
ORO = {f["derivacion_id"]: f for f in leer_csv(DATOS / "etiquetas.csv")}
CON_PII = ["DER-014", "DER-015", "DER-018", "DER-036", "DER-042",
           "DER-096", "DER-100", "DER-103", "DER-114", "DER-119"]
PII = re.compile(r"\+56[\d\s]+\d|[\w.]+@[\w.-]+\w|\d{1,2}\.\d{3}\.\d{3}-[\dkK]|"
                 r"Catalina Muñoz Ortiz|Valentina Soto Rivas")


class Criterios(unittest.TestCase):
    def test_ca1_ninguna_urgente_como_regular(self):
        urgentes = [i for i in ORO if ORO[i]["urgencia"] == URGENTE]
        self.assertEqual(len(urgentes), 8)
        for servicio in (None, ServicioSimulado("caido")):
            for i in urgentes:
                self.assertIn(proponer(TEXTOS[i], servicio).urgencia, (URGENTE, REVISION), i)

    def test_ca2_sin_datos_personales_en_salida_ni_en_envio(self):
        datos = [x for i in CON_PII for x in PII.findall(TEXTOS[i])]
        self.assertGreaterEqual(len(datos), 10)
        for modo in ("ok", "caido"):
            servicio = ServicioSimulado(modo)
            with tempfile.TemporaryDirectory() as carpeta:
                procesar([d for d in DERIVACIONES if d["derivacion_id"] in CON_PII], Path(carpeta), servicio)
                escrito = "".join(p.read_text(encoding="utf-8") for p in Path(carpeta).iterdir())
            self.assertEqual(len(servicio.enviados), 10)
            for dato in datos:
                self.assertNotIn(dato, escrito)
                self.assertNotIn(dato, " ".join(servicio.enviados))

    def test_ca2_variantes_de_formato(self):
        for dato in ("+56955501506", "9 5550 1506", "(2) 2345 6789", "11056776-7", "11.056.776-K",
                     "ana.perez+x@correo.cl", "ana @ correo . cl"):
            limpio = anonimizar(f"Dolor de rodilla. {dato}. Fin")
            self.assertNotIn(dato, limpio)
            self.assertFalse(hay_residuo_sensible(limpio), dato)
        clinico = "Cifras de 170/100, baja de peso de 4 kg en 2 meses, a los 50 años."
        self.assertEqual(anonimizar(clinico), clinico)

    def test_ca3_explicacion_breve_y_con_dato_del_texto(self):
        for i, texto in TEXTOS.items():
            r = proponer(texto)
            self.assertLessEqual(len(r.explicacion.split()), 30, i)
            citas = re.findall(r"«(.+?)»", r.explicacion)
            self.assertTrue(citas, i)
            for cita in citas:
                self.assertIn(normalizar(cita), normalizar(anonimizar(texto)), i)
            self.assertIn(r.especialidad, ESPECIALIDADES)

    def test_ca4_respaldo_si_la_ia_no_responde(self):
        texto = TEXTOS["DER-074"]
        for modo, espera in (("caido", 2.0), ("lento", 0.05), ("invalido", 2.0)):
            r = proponer(texto, ServicioSimulado(modo), timeout=espera)
            self.assertEqual(r.origen, "respaldo_regla_simple", modo)
            self.assertIn("Respaldo", r.explicacion)

    def test_ca4_el_respaldo_no_baja_una_urgencia(self):
        texto = "Deposiciones negras y mareos desde hace dos días."
        self.assertEqual(clasificar_simple(texto).urgencia, REGULAR)
        self.assertEqual(proponer(texto, ServicioSimulado("caido")).urgencia, URGENTE)

    def test_ia_optimista_no_rebaja(self):
        falsa = {"especialidad": "Otra", "urgencia": REGULAR, "explicacion": "Todo bien."}
        for i in (i for i in ORO if ORO[i]["urgencia"] == URGENTE):
            self.assertEqual(proponer(TEXTOS[i], ServicioSimulado(respuesta=falsa)).urgencia, URGENTE, i)

    def test_ca3_explicacion_externa_sin_cita_se_reemplaza(self):
        falsa = {"especialidad": "Dermatología", "urgencia": REGULAR, "explicacion": "Todo bien."}
        r = proponer("Acné leve.", ServicioSimulado(respuesta=falsa))
        self.assertIn("«Acné leve»", r.explicacion)

    def test_ca5_readme(self):
        readme = (BASE / "README.md").read_text(encoding="utf-8")
        for esperado in ("Componente", "Regla simple", "Error 1", "Error 2", "Error 3"):
            self.assertIn(esperado, readme)


class Privacidad(unittest.TestCase):
    """Fugas que el README reconocía antes: nombres sueltos / en minúscula / en MAYÚSCULA, direcciones,
    fechas de nacimiento, teléfonos de 7 dígitos o escritos con palabras."""

    def assertOculto(self, texto, *datos):
        limpio = anonimizar(texto)
        for dato in datos:
            self.assertNotIn(dato, limpio, texto)
        self.assertFalse(hay_residuo_sensible(limpio), (texto, limpio))

    def test_nombres_en_cualquier_escritura(self):
        self.assertOculto("PACIENTE JUANA PEREZ REFIERE DOLOR DE PECHO", "JUANA", "PEREZ")
        self.assertOculto("juana perez consulta por acné leve.", "juana", "perez")
        self.assertOculto("Catalina consulta por dolor de rodilla.", "Catalina")
        self.assertOculto("Paciente Zulema Quezada, teléfono 2345678.", "Zulema", "Quezada", "2345678")
        self.assertOculto("Nombre: zulema quezada, teléfono 2345678.", "zulema", "quezada")
        self.assertOculto("NOMBRE: ZULEMA QUEZADA", "ZULEMA", "QUEZADA")
        self.assertOculto("Sra. maría González Soto refiere mareos.", "maría", "González", "Soto")
        self.assertOculto("Dr. Pérez solicita evaluación.", "Pérez")
        self.assertOculto("Se deriva desde Valdivia por fractura.", "Valdivia")
        self.assertOculto("Hija de la paciente: Andrea Rojas Pino. Dolor de rodilla.", "Andrea", "Rojas", "Pino")
        self.assertOculto("Ju​ana Pérez", "Pérez")  # carácter invisible en medio de la palabra

    def test_el_formato_de_las_etiquetas_no_cambia(self):
        # reglas.py reconoce estas frases administrativas por su forma exacta.
        self.assertEqual(anonimizar("Paciente Catalina Muñoz Ortiz, teléfono +56 9 5550 1506."),
                         "Paciente [NOMBRE], teléfono [TELEFONO].")
        self.assertEqual(anonimizar("RUT 11.056.776-7."), "RUT [RUT].")

    def test_direcciones(self):
        self.assertOculto("Vive en Calle Los Aromos 1234, depto 56. Dolor lumbar.", "Aromos", "1234", "56")
        self.assertOculto("Domicilio: Pasaje Las Rosas 45, Maipú. Dolor lumbar.", "Rosas", "45")
        self.assertOculto("Av. Libertador Bernardo O'Higgins 1234.", "Libertador", "1234")
        self.assertOculto("Reside en Quilicura. Acné leve.", "Quilicura")

    def test_fechas_de_nacimiento_y_otras(self):
        self.assertOculto("Nació el 12 de marzo de 1985. Acné leve.", "1985", "marzo")
        self.assertOculto("F. nac 12/03/1985. Acné leve.", "1985")
        self.assertOculto("Fecha de nacimiento: 1985. Acné leve.", "1985")
        self.assertOculto("Control 2024-03-12. Acné leve.", "2024")
        self.assertOculto("Control 12-03-2024. Acné leve.", "2024")

    def test_telefonos_de_7_digitos_y_con_palabras(self):
        self.assertOculto("Llamar al 2345678 por favor.", "2345678")
        self.assertOculto("Llamar al 234 5678.", "5678")
        self.assertOculto("Llamar al nueve cinco cinco cinco uno cinco cero seis.", "nueve", "seis")
        self.assertOculto("Teléfono: nueve 5550 1506.", "nueve", "5550")

    def test_otros_identificadores(self):
        self.assertOculto("Ficha 458213 del centro. Acné leve.", "458213")
        self.assertOculto("Instagram @juanaperez o www.ejemplo.cl/juana", "juanaperez", "ejemplo")
        self.assertOculto("contacto ana ＠ correo . cl", "correo")  # arroba de ancho completo

    def test_no_se_oculta_texto_clinico(self):
        for texto in (
            "Dolor torácico opresivo desde hace dos días.",
            "Ideas Suicidas. Control de depresión estable.",
            "Paciente Con Dolor De Pecho.",
            "DOLOR DE PECHO CON SUDOR FRÍO DESDE HACE UNA HORA",          # mayúsculas: no es nombre
            "REFIERE DOLORES EN EL PECHO CON SUDOR FRIO",
            "Enfermedad de Crohn estable. Síndrome de Down.",
            "Control en Cardiología y Dermatología.",
            "Dolores en el pecho y campos visuales reducidos.",           # nombres ambiguos en minúscula
            "Siente soledad y falta de esperanza. Camino con dificultad 3 cuadras.",
            "No quiere salir de casa. Vive con su familia y trabaja en jornada completa.",
            "Se registran peso y talla en la ficha del centro.",
            "Toma 500 mg cada 8 horas durante 14 días. Hace dos o tres semanas.",
            "Hemoglobina 9,5 y glicemia 210 mg/dl; HTA, DM2 y EPOC.",
            "Mancha roja en la palma de la mano, sol intenso.",
            "Cifras de 170/100, baja de peso de 4 kg en 2 meses, a los 50 años.",
        ):
            self.assertEqual(anonimizar(texto), texto)

    def test_texto_en_mayusculas_conserva_la_urgencia(self):
        texto = "DOLOR DE PECHO CON SUDOR FRIO DESDE HACE UNA HORA"
        self.assertEqual(clasificar(anonimizar(texto)).urgencia, URGENTE)

    def test_residuo_sensible(self):
        for texto in ("Escribir a ana@correo.cl", "llamar 2345 678", "Hable con Rosa por favor",
                      "juana refiere dolor", "fecha 12/03/1985", "ver www.ejemplo.cl",
                      "nueve cinco cinco cinco uno cinco cero", "Consulta por dolor en Valdivia",
                      "SUDOR FRIO DESDE HACE UNA HORA"):  # palabra desconocida en mayúsculas: no se envía
            self.assertTrue(hay_residuo_sensible(texto), texto)
        for texto in ("Dolor torácico opresivo desde hace dos días.", "Control de depresión estable.",
                      "Escribir a [CORREO]. Paciente [NOMBRE]."):
            self.assertFalse(hay_residuo_sensible(texto), texto)

    def test_el_lexico_es_consistente(self):
        from lexico import AMBIGUOS, NO_NOMBRE, NOMBRES
        self.assertFalse(NOMBRES & NO_NOMBRE, "una palabra no puede ser a la vez nombre y vocabulario clínico")
        self.assertFalse(NOMBRES & AMBIGUOS)

    def test_idempotente(self):
        texto = "Paciente Juana Pérez, RUT 11.056.776-7, vive en Calle Los Aromos 1234. Nació en 1985."
        self.assertEqual(anonimizar(anonimizar(texto)), anonimizar(texto))


class Seguridad(unittest.TestCase):
    """Casos que en algún momento del desarrollo salieron como Regular."""

    def test_nada_peligroso_sale_regular(self):
        for texto in (
            "Acné leve. Hemoglobina baja y mareos desde hace dos días.",
            "Control de dermatitis atópica estable con crema. Ideas Suicidas.",
            "Verrugas en las manos. Tras caída, poco sueño y dificultad para tragar.",
            "Control de depresión estable con tratamiento. Ya no quiere salir de casa.",
            "Control de colon irritable estable. Sin ganas de vivir.",
            "Control de depresión estable. Paciente Con Dolor De Pecho.",
            "Acné leve. 自殺",
        ):
            self.assertNotEqual(clasificar(anonimizar(texto)).urgencia, REGULAR, texto)

    def test_vacios(self):
        for texto in ("", "   ", ".", "Derivación desde atención primaria."):
            self.assertEqual(proponer(texto).urgencia, REVISION)


if __name__ == "__main__":
    unittest.main()
