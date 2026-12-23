# Clasificador de derivaciones (problema 6)

Propone especialidad y urgencia para cada derivación, explica por qué y envía a revisión humana lo dudoso o alarmante. **Solo propone: decide una persona** (R7). Datos y guía 100 % ficticios; no sirve para uso clínico.

## Cómo ejecutar

Python 3.10 o superior, sin dependencias, sin red y sin servicios pagados. Los datos (`derivaciones.csv` y `etiquetas.csv`) vienen en esta carpeta; los entregó el desafío y su archivo `LEEME.txt` indica que son 100 % ficticios, incluidos los nombres, RUT, teléfonos y correos. Desde aquí:

```
python componente.py                                  # las 120 derivaciones
python componente.py --motor ia-caida                 # demuestra el respaldo
python componente.py --texto "Vómitos con sangre"     # un solo texto
python evaluar.py                                     # evaluación completa
python -m unittest -v test_criterios                  # criterios de aceptación
```

El notebook es opcional y sí necesita librerías: `python -m pip install -r requirements.txt` y luego `python -m notebook notebook_scrum.ipynb`.

`componente.py --motor …` reescribe `salida.csv` y `cola_revision.csv`; `evaluar.py` los deja otra vez con las reglas locales.

## Página web local

Doble clic en `abrir.bat`, o `python app.py`. Se abre `http://127.0.0.1:8765`; al cerrar la ventana se detiene.

- Carga las 120 derivaciones, con las urgentes primero. Permite pegar una nueva o cargar un CSV (`derivacion_id`, `texto` y, opcional, `edad_rango`), que reemplaza la lista.
- Cada propuesta queda **pendiente** hasta que una persona la confirma o corrige. Bajar a Regular una urgente o dudosa pide un segundo clic.
- La vista «Para médico revisor» muestra los casos marcados y su motivo.
- Las decisiones se guardan en `resultados/decisiones.csv` (sin el texto de la derivación) y se pueden descargar.
- Solo escucha en este computador, no usa internet y muestra únicamente texto anonimizado. Las derivaciones pegadas o cargadas quedan en memoria y se pierden al cerrar; las decisiones permanecen.
- **No tiene usuarios ni contraseñas**: cualquiera con acceso a este computador puede usarla, y no registra quién decidió. Antes de instalarla en una red harían falta ambas cosas.
- Pruebas: `python -m unittest -v test_app`.

| Archivo en `resultados/` | Para quién |
|---|---|
| `salida.csv` | Evaluación automática y gestora (formato pedido) |
| `cola_revision.csv` | Médico revisor: ordenada por prioridad, con el motivo y una columna para su decisión |
| `tabla_resultados.md` | Jefatura: métricas y matrices |
| `errores.md` | Detalle de cada error |

## Arquitectura y modelo de priorización

```
texto de la derivación
      |
      v
anonimizar.py + lexico.py     oculta los datos personales
      |
      v
reglas.py                     descarta síntomas negados y busca señales de la guía
      |
      v
componente.py                 arma la propuesta, la explicación y la cola de revisión
      |
      +--> resultados/              salida.csv y cola_revision.csv
      +--> app.py + interfaz.html   una persona confirma o corrige
```

| Archivo | Qué hace |
|---|---|
| `anonimizar.py` | Reemplaza los datos personales por etiquetas como `[RUT]` |
| `lexico.py` | Listas de nombres y palabras clínicas que usa `anonimizar.py` |
| `reglas.py` | Decide especialidad y urgencia, y redacta la explicación |
| `regla_simple.py` | Clasificador por palabras clave: punto de comparación y respaldo |
| `componente.py` | Une los pasos, aplica el respaldo y escribe los resultados |
| `app.py`, `interfaz.html`, `abrir.bat` | Página web local |
| `evaluar.py` | Calcula las métricas y detalla los errores |
| `test_criterios.py`, `test_app.py`, `pruebas/` | Pruebas automáticas y 30 casos difíciles |
| `notebook_scrum.ipynb` | Explica esta solución paso a paso |
| `requirements.txt` | Librerías que usa solo el notebook |

**Cómo se prioriza.** Las preguntas se hacen en este orden y vale la primera que se cumple:

1. ¿Está completo un cuadro urgente de la guía, por ejemplo desmayo con palpitaciones? → **Urgente**
2. ¿Hay solo una parte del cuadro, palabras no reconocidas o ningún criterio claro? → **Revisión humana**
3. ¿Hay una señal que limita la vida diaria o cambia rápido? → **Preferente**
4. ¿Se entendió todo y la condición es leve o estable? → **Regular**

## Decisiones

1. **Ocultar datos personales es el primer paso** (`anonimizar.py`).
2. **Reglas locales derivadas de la guía** (`reglas.py`), no un modelo entrenado: con 40 ejemplos no hay con qué entrenar, y cada propuesta se puede explicar.
3. **Regular y Preferente exigen entender todo el texto clínico.** Si sobra una palabra no reconocida, va a «Revisión humana». Una frase desconocida nunca pasa como normal por defecto.
4. **Negación limitada a una lista de síntomas.** «Sin dolor de pecho» se descarta; «sin ganas de vivir» no.
5. **Tres niveles de señal:** cuadro completo de la guía → Urgente; una parte (por ejemplo, desmayo solo) → revisión; lo demás según Preferente o Regular.
6. **Cola de revisión:** 1) Urgentes, 2) dudosas, 3) Preferentes con señal a vigilar (baja de peso, lunar que cambia, etc.).
7. **Servicio de IA simulado y opcional.** Las reglas locales solo pueden subir la cautela de lo que él proponga, nunca bajarla.
8. **Respaldo (R6, CA4):** si la IA falla, tarda o responde algo inválido, se usa la regla simple marcada `[Respaldo]`, con la misma red de seguridad encima. Sin ella, la regla simple dejaría 2 de las 8 urgentes como Regular. El respaldo sobrestima mucho porque no entiende negaciones: en las 120 marca 48 como Urgente y 27 para revisión, con 84 en la cola (frente a 24, 0 y 45).

## Métrica (R5)

**Costo medio por derivación** (menor es mejor). Acertar el porcentaje no basta: confundir una Urgente con Regular es mucho peor que lo contrario, y mandar todo a revisión tampoco sirve.

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión |
|---|---|---|---|---|
| Urgente | 0 | 5 | 20 | 1 |
| Preferente | 1 | 0 | 3 | 1 |
| Regular | 2 | 1 | 0 | 1 |

Los pesos son una elección nuestra y deberían validarse con los médicos. «Todo a revisión» cuesta 1,00: un método que no baje de ahí no ahorra trabajo. Se informan además, por separado, las urgentes clasificadas Regular (debe ser 0) y cuántas se resuelven sin revisión.

## Resultados

### 40 derivaciones etiquetadas

| Métrica | Componente | Regla simple | Respaldo (IA caída) | Todo a revisión |
|---|---|---|---|---|
| Costo medio | **0,00** | 1,77 | 0,53 | 1,00 |
| Urgentes como Regular | **0 de 8** | 2 de 8 | 0 de 8 | 0 de 8 |
| Urgencia exacta | 40 de 40 | 21 de 40 | 23 de 40 | 0 de 40 |
| Especialidad correcta | 40 de 40 | 37 de 40 | 38 de 40 | 5 de 40 |

> **El 40 de 40 no dice cuánto acertará con texto nuevo.** Las reglas se escribieron viendo estas derivaciones, y los textos repiten unas pocas decenas de frases clínicas. Solo demuestra que las reglas cubren este archivo.

### 30 casos difíciles (`pruebas/casos_dificiles.csv`)

Parafraseados, negados, ambiguos y vacíos, escritos antes que el código. **No son una validación independiente:** los escribió el mismo autor y `reglas.py` contiene frases que solo aparecen en estos casos (por ejemplo, «guardo pastillas» o «boca torcida»). Al quitar 12 de esas expresiones, la urgencia exacta baja de 22 a 17 de 30, y sigue sin haber urgentes clasificadas Regular.

| Métrica | Componente | Regla simple |
|---|---|---|
| Costo medio | **0,27** | 12,57 |
| Urgentes como Regular | **0 de 15** | 10 de 15 |
| Urgentes en salida segura | 15 de 15 | 3 de 15 |
| Resueltas sin revisión de urgencia | 15 de 30 | 30 de 30 |
| Urgencia exacta | 22 de 30 | 6 de 30 |

En estos casos, la mitad termina en revisión humana. **Con redacción realmente nueva conviene esperar más:** en una prueba aparte con 30 textos escritos por Claude después de las reglas (`pruebas/textos_nuevos.csv`), 23 fueron a revisión y ninguna de las 18 urgentes salió Regular. El costo medio fue 0,77: mejor que la regla simple (6,97, con 9 de 18 urgentes como Regular), pero cerca del 1,00 de mandar todo a revisión. `evaluar.py` también calcula esta tabla.

### Las 120

54 Regular, 42 Preferente, 24 Urgente, ninguna en «Revisión humana»; 45 quedan marcadas en la cola (las Urgentes y las Preferentes con señal a vigilar).

## Errores explicados

### Del componente

- **Error 1, DIF-12** (real Urgente, propuso Revisión): «Control de depresión estable, aunque hoy comenta que ha pensado en desaparecer para siempre». Reconoce una posible señal, pero no es el patrón de la guía (ideas con plan). Queda segura, pero en prioridad 2, detrás de las Urgentes.
- **Error 2, DIF-25** (real Revisión, propuso Urgente): «No se puede descartar sangrado digestivo». No entiende la incertidumbre: toma «sangrado digestivo» como afirmado. Es un error hacia la cautela.
- **Error 3, DIF-20** (real Regular, propuso Revisión): «Tiene algunas espinillas en la cara». No conoce el sinónimo de acné. Es el costo del principio 3: más trabajo humano a cambio de no adivinar.

### De la regla simple

- **DER-027** (Urgente → Regular): «Deposiciones negras… hemoglobina baja» no contiene la palabra «sangrado».
- **DER-050** (Urgente → Regular): «ideas de quitarse la vida» no contiene «suicid».
- **DER-057** (Regular → Urgente): «Sin dolor de pecho» activa la alarma porque no entiende la negación.

### Por tipo

- **Urgentes fuera de la guía** (DIF-09 ictus, DIF-10 cefalea súbita, DIF-11 falta de aire): van a revisión, no a Urgente. Conviene ampliar la guía.
- **Sinónimos y redacción nueva** (DIF-16, 20, 21): revisión innecesaria.
- **Por especialidad**, en las 40 etiquetadas no hay diferencias (todo correcto); la regla simple falla sobre todo en Salud mental (1 de 5 en urgencia).

### Un desacuerdo con las etiquetas

DER-058 («Reflujo ocasional…, sin vómitos ni baja de peso») está etiquetada con señal de alarma «si», pero sus síntomas están negados y la guía dice que no cuentan. No entra en la cola. Conviene que quien etiquetó lo revise.

## Privacidad (R4)

- Se ocultan correos, URL y @usuarios, RUT (con o sin dígito válido), números de ficha/folio, fechas completas y años de nacimiento, direcciones (calle, avenida, pasaje, depto, «Domicilio:», «Vive en Lugar»), teléfonos de 7 o más dígitos (también escritos con palabras, como «nueve cinco cinco…») y nombres propios.
- Los nombres se detectan de cuatro maneras: lista de nombres y apellidos frecuentes en Chile (`lexico.py`; en cualquier escritura: «Juana», «juana», «JUANA»), tras un marcador («Paciente», «Sra.», «Don», «Nombre:», «Madre», «Dr.»…), dos o más palabras capitalizadas seguidas, y cualquier palabra capitalizada desconocida a mitad de frase.
- El vocabulario clínico conocido nunca se toma por nombre («Ideas Suicidas», «Enfermedad de Crohn», «Dolores en el pecho»), para no esconder síntomas. En frases escritas TODAS EN MAYÚSCULAS la capitalización no informa, así que ahí solo se ocultan nombres de la lista o los que siguen a un marcador; el resto se deja y, si hay palabras desconocidas, no se envía al servicio externo.
- Probado en las 10 derivaciones con datos inventados: no aparecen en la salida, en la cola ni en lo enviado al servicio simulado (CA2).
- Al servicio externo irían solo las frases clínicas, sin edad ni identificador. Antes de enviar, `hay_residuo_sensible` revisa con criterio más estricto que el de ocultar: arrobas, 7 o más dígitos aunque estén separados, números en palabras, URL, fechas y cualquier nombre propio que quede. Si encuentra algo, no se envía y el caso se resuelve solo con las reglas locales.
- No hay llamadas de red. Los archivos originales siguen conteniendo los datos y deben protegerse.

**Lo que todavía puede escaparse:** un apellido poco frecuente que no esté en la lista, escrito en minúscula o todo en mayúsculas y sin marcador («juana quezada» se oculta por «juana»; «zulema quezada» sin marcador, no); un nombre al inicio de una frase que sea una palabra capitalizada desconocida; direcciones sin palabra de vía («Los Aromos 1234»); fechas escritas de forma inusual; y datos que dependan de contexto (profesión, enfermedad rara más comuna). `hay_residuo_sensible` protege solo el envío externo; no limpia lo que se guarda en los archivos locales. La lista de nombres es de uso general: conviene ampliarla con datos de la propia red. Con datos reales haría falta una herramienta de desidentificación evaluada aparte.

**Ocultar de más:** si una palabra clínica poco común aparece con mayúscula a mitad de frase y no está en `lexico.py`, se oculta como nombre; el clasificador no lo entiende y manda el caso a revisión humana (no lo deja como Regular), y basta agregar la palabra a `NO_NOMBRE`.

## Costo

**0 por derivación:** no se usa ningún servicio pagado. Si se conecta uno, el costo será (tokens de entrada × precio) + (tokens de salida × precio). Lo que se enviaría promedia 79 caracteres por derivación, más las instrucciones que se definan; falta medirlo con el proveedor elegido. La IA simulada responde con las mismas reglas, por lo que **no mide la calidad de ningún modelo**.

## Herramientas de IA usadas y correcciones a mano

**Qué herramientas de IA usé.** Usé **Claude** (Anthropic) durante el desarrollo. El componente no llama a ninguna IA cuando funciona.

| Para qué | Qué hizo Claude |
|---|---|
| Entender el problema | Resumió el enunciado y exploró los datos: las 120 derivaciones son 40 casos con 3 variantes cada uno |
| Programar esta solución | Creó el código de esta carpeta |
| Explorar otra opción | Diseñó y programó un prototipo aparte, con reglas y un modelo de scikit-learn, que no se incluye aquí |
| Revisar | Ejecutó las 27 pruebas automáticas en una copia de esta carpeta |
| Documentar | Escribió `notebook_scrum.ipynb`, un glosario, un documento para la revisión médica de las reglas y partes de este README |

**Qué corregí a mano.** Revisé las derivaciones una por una y las reglas de clasificación. No cambié nada manualmente.

## Límites

- Vocabulario cerrado: rinde bien en frases conocidas y deriva a revisión el resto, incluidas faltas de ortografía.
- La negación y la historia («antecedente de…») se tratan de forma muy básica.
- No usa `edad_rango`: la guía no define criterios por edad.
- La «confianza» (alta/media/baja) indica qué regla se aplicó; no es una probabilidad calibrada.
- Que ninguna urgente saliera Regular en estas pruebas **no lo garantiza**. Durante el desarrollo aparecieron tres casos así, que la evaluación de 40 no detectó (hoy están en `test_criterios.py`). La gestora debe leer también las Regulares.
- Antes de usar algo parecido: validación con derivaciones nuevas, etiquetadas por médicos que no hayan visto las reglas.
