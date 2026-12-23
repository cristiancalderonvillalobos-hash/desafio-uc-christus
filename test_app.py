"""Pruebas de la página local:  python -m unittest -v test_app"""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from app import crear_servidor
from componente import DATOS


class Pagina(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.ruta = Path(self.carpeta.name) / "decisiones.csv"
        self.servidor = crear_servidor(0, DATOS / "derivaciones.csv", self.ruta)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.host = f"127.0.0.1:{self.servidor.server_port}"

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        self.carpeta.cleanup()

    def pedir(self, ruta, cuerpo=None, **cabeceras):
        c = http.client.HTTPConnection(self.host, timeout=5)
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        if datos is not None:
            cabeceras.setdefault("Content_Type", "application/json")
        c.request("GET" if datos is None else "POST", ruta, datos,
                  {k.replace("_", "-"): v for k, v in cabeceras.items()})
        r = c.getresponse()
        texto = r.read().decode("utf-8-sig")
        c.close()
        return r.status, texto

    def lote(self):
        return json.loads(self.pedir("/api/lote")[1])["items"]

    def test_carga_ordenada_y_sin_datos_personales(self):
        self.assertEqual(self.pedir("/")[0], 200)
        items = self.lote()
        self.assertEqual(len(items), 120)
        self.assertEqual(items[0]["urgencia"], "Urgente")
        self.assertEqual([i["prioridad"] for i in items], sorted(i["prioridad"] for i in items))
        for dato in ("+56 9", "correo-ficticio", "11.056.776", "Catalina"):
            self.assertNotIn(dato, self.pedir("/api/lote")[1])

    def test_texto_decision_y_descarga(self):
        estado, r = self.pedir("/api/texto", {"texto": "Vómitos con sangre. Escribir a ana@correo.cl"})
        self.assertEqual(estado, 200)
        clave = json.loads(r)["clave"]
        item = next(i for i in self.lote() if i["clave"] == clave)
        self.assertEqual(item["urgencia"], "Urgente")
        self.assertNotIn("ana@correo.cl", item["texto"])
        self.assertIsNone(item["decision"], "nada se decide sin una persona")

        estado, r = self.pedir("/api/decision", {"clave": clave, "especialidad": "Gastroenterología",
                                                 "urgencia": "Urgente"})
        self.assertEqual((estado, json.loads(r)["estado"]), (200, "aceptada"))
        self.assertIn("aceptada", self.ruta.read_text(encoding="utf-8"))
        descarga = self.pedir("/api/descarga")[1]
        self.assertIn("aceptada", descarga)
        self.assertNotIn("ana@correo.cl", descarga + self.ruta.read_text(encoding="utf-8"))

    def test_decision_invalida(self):
        clave = self.lote()[0]["clave"]
        for urgencia in ("Revisión humana", "", "Otra cosa"):
            self.assertEqual(self.pedir("/api/decision", {"clave": clave, "especialidad": "Otra",
                                                          "urgencia": urgencia})[0], 400)
        self.assertFalse(self.ruta.exists())

    def test_cargar_csv(self):
        contenido = "derivacion_id;texto\nX-1;Acné leve.\n=2+2;Fractura expuesta de tibia.\n"
        self.assertEqual(self.pedir("/api/csv", {"contenido": contenido})[0], 200)
        self.assertEqual([i["urgencia"] for i in self.lote()], ["Urgente", "Regular"])
        self.assertIn("'=2+2", self.pedir("/api/descarga")[1])
        self.assertEqual(self.pedir("/api/csv", {"contenido": "a,b\n1,2\n"})[0], 400)
        self.assertEqual(len(self.lote()), 2)

    def test_solo_acceso_local(self):
        self.assertEqual(self.servidor.server_address[0], "127.0.0.1")
        cuerpo = {"texto": "Acné leve."}
        self.assertEqual(self.pedir("/api/lote", Host="atacante.example")[0], 403)
        self.assertEqual(self.pedir("/api/texto", cuerpo, Origin="http://atacante.example")[0], 403)
        self.assertEqual(self.pedir("/api/texto", cuerpo, Content_Type="text/plain")[0], 403)
        self.assertEqual(self.pedir("/../componente.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
