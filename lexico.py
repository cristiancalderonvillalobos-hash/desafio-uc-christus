"""Listas de palabras que usa anonimizar.py para decidir qué es un nombre propio.

Todo se guarda sin tildes ni mayúsculas (ñ -> n), así "Muñoz", "MUÑOZ" y "munoz" son la misma entrada.
Se escriben aquí con tildes por legibilidad y se pliegan al cargar.

- NOMBRES: nombres y apellidos frecuentes en Chile. Se ocultan en cualquier forma de escritura.
- AMBIGUOS: nombres que además son palabras comunes o clínicas ("Dolores", "Rosa", "Campos").
  Solo cuentan como nombre si están capitalizados; en minúscula se dejan ("dolores en el pecho").
- NO_NOMBRE: vocabulario clínico y administrativo. Una palabra de esta lista NUNCA se toma por
  nombre aunque venga con mayúscula inicial ("Dolor Torácico", "Control en Cardiología").

Si una palabra clínica se oculta por error, el caso va a revisión humana (falla hacia lo seguro);
si falta un nombre, puede escaparse. Por eso conviene ampliar NOMBRES con datos de la propia red.
"""
import unicodedata


def plegar(palabra: str) -> str:
    """Minúsculas y sin tildes: 'Muñoz' -> 'munoz'."""
    sin_marcas = "".join(c for c in unicodedata.normalize("NFKD", palabra) if not unicodedata.combining(c))
    return sin_marcas.lower()


def _conjunto(texto: str) -> frozenset:
    return frozenset(plegar(p) for p in texto.split())


CONECTORES = _conjunto("de del la las los")

_NOMBRES_DE_PILA = """
Juan José Luis Carlos Jorge Pedro Manuel Francisco Miguel Antonio Cristian Cristóbal Sebastián Matías
Nicolás Benjamín Vicente Martín Joaquín Diego Felipe Ignacio Andrés Alejandro Daniel David Gabriel Gonzalo
Rodrigo Patricio Ricardo Roberto Sergio Eduardo Fernando Javier Claudio Mauricio Marcelo Héctor César Raúl
Óscar Mario Hugo Pablo Rafael Alberto Álvaro Esteban Fabián Iván Julio Lorenzo Mateo Maximiliano Nelson
Omar Ramón Renato René Samuel Víctor Wilson Agustín Bastián Cristofer Jeremy Kevin Brayan Byron Darío
Elías Emilio Enrique Guillermo Gustavo Isaac Ismael Jaime Jonathan Leonardo Lucas Marco Marcos Mauro
Moisés Pascual Rolando Rodolfo Salvador Ulises Xavier Yerko Cristián Germán Hernán Ariel Aníbal Arturo
María Ana Carmen Camila Catalina Valentina Constanza Javiera Francisca Daniela Carolina Paola Andrea
Valeria Antonia Florencia Ignacia Josefa Sofía Isabel Mónica Patricia Claudia Marcela Verónica Sandra
Karen Ximena Gabriela Fernanda Natalia Pamela Paulina Bárbara Beatriz Cecilia Cristina Elena Eliana
Emilia Eugenia Fabiola Gladys Graciela Inés Isidora Jacqueline Jessica Josefina Juana Julia Karina Laura
Leticia Lidia Liliana Lorena Lucía Luisa Macarena Magdalena Manuela Marisol Marta Mariana Matilde Miriam
Nancy Noemí Norma Olga Paloma Priscila Raquel Rebeca Renata Rita Romina Roxana Sabrina Silvia Sonia
Susana Tamara Teresa Vanessa Viviana Yasna Yolanda Zoila Amanda Alejandra Alicia Amelia Anita Ariela
Belén Berta Bianca Brenda Carla Celia Clarisa Dayana Denisse Dominique Elisa Erika Estefanía Evelyn
Fanny Fiorella Francesca Génesis Giselle Haydée Ingrid Ivonne Jocelyn Jovita Katherine Kathy Lissette
Lucila Mabel Maite Maribel Marlene Mayra Melissa Milena Mirta Nadia Natacha Nicole Nidia Noelia
Rosana Selena Sharon Soraya Stephanie Tania Tatiana Thais Úrsula Vania Wendy Yessica Yenny Zulema Eva
Lourdes Pía Nora Dora Sara Lara Elsa Irma Ema Julieta Luciana Martina Mía Emma Ema Trinidad Agustina
"""

_APELLIDOS = """
González Muñoz Díaz Pérez Soto Contreras Silva Martínez Sepúlveda Morales Rodríguez López Araya
Hernández Espinoza Vásquez Vázquez Tapia Gutiérrez Castro Pizarro Álvarez Fernández Sánchez Ramírez Ortiz
Rivas Riquelme Carrasco Jara Herrera Gómez Valenzuela Vergara Figueroa Sandoval Molina Núñez Saavedra
Aguilera Godoy Olivares Orellana Poblete Miranda Medina Ibáñez Escobar Cabrera Navarro Salazar Vidal
Leiva Mendoza Pavez Zúñiga Ruiz Guzmán Gallardo Maldonado Henríquez Villalobos Calderón Carvajal
Cárdenas Bustos Pereira Ortega Rivera Alarcón Barrera Bernal Bobadilla Cifuentes Concha Cornejo Donoso
Durán Echeverría Elgueta Espinosa Farías Fredes Gálvez Garrido García Gajardo Hidalgo Hormazábal
Inostroza Jiménez Larenas Lizama Loyola Macías Marchant Mardones Matus Mella Meza Moya Neira Ojeda
Olmos Opazo Oyarzún Pacheco Palacios Pastén Pedraza Peralta Pezoa Quezada Quintana Quiroz Quinteros
Retamal Rebolledo Roa Rubilar Sanhueza Santibáñez Sáez Seguel Solís Sotomayor Tobar Toledo Troncoso
Ulloa Urbina Urrutia Valdebenito Valdés Valdivia Vallejos Vargas Varas Venegas Villagrán Yáñez Zamora
Zapata Zavala Zurita Acuña Aedo Aravena Arancibia Arellano Ávila Ayala Baeza Barahona Barraza Bascuñán
Benavides Burgos Cáceres Cancino Carrillo Catalán Chávez Cisternas Barros Luco Trudeau Lillo Lira Lobo
Mansilla Marín Montecinos Mondaca Morán Muñoz Nahuelpán Painemal Huenchuleo Millalonco Quilodrán Rojel
Contador Candia Cuevas Fica Gatica Ibarra Oliva Pérez Parada Pincheira Pinilla Rozas Sagredo Zambrano
"""

# Nombres que además son palabras comunes: solo cuentan con mayúscula inicial.
_AMBIGUOS = """
Dolores Rosa Pilar Mar Luz Sol Paz Cruz Gloria Soledad Esperanza Consuelo Mercedes Amparo Victoria
Estrella Alba Nieves Clara Iris Violeta Margarita Rocío Flor Blanca Blanco Moreno Morena Rojas Rojo
Cortés Peña Santos Reyes Rubio Bravo Vega Luna Mora Mesa Salas Parra Pardo Palma Campos Flores Ríos
Sierra Lagos Plaza Cerda Santiago Tomás Rosario Concepción Ángeles Perla Dulce Rubí Esmeralda Candelaria
León Pinto Vera Toro Cano Guerra Fierro Hierro Correa Delgado Naranjo Robles Rosales Salinas Valencia
Paredes Torres Fuentes Castillo Santos Ramos Lobos Román Pía
"""

NOMBRES = _conjunto(_NOMBRES_DE_PILA + _APELLIDOS)
AMBIGUOS = _conjunto(_AMBIGUOS)
# Una palabra ambigua no debe quedar también como nombre "firme".
NOMBRES = NOMBRES - AMBIGUOS

NO_NOMBRE = _conjunto("""
a al algo algún alguna ante antes aquí así aún aunque bajo cada casi como con contra cuando cuenta cuyo
de del desde donde dos durante el ella ellos en entre era es esta están este esto fue ha hace han hasta
hay la las le les lo los más me mi mis muy ni no nos nuestro o para pero por porque que se sea según
ser si sin sino sobre su sus también tan tanto te tiene tras tu un una uno unos y ya hoy ayer anoche
mañana todo toda todos todas nada mucho mucha poco poca siempre nunca además luego después
actualmente aproximadamente aprox leve moderado moderada severo severa intenso intensa crónico
crónica agudo aguda estable progresivo progresiva recurrente persistente frecuente frecuentes ocasional
bajo baja alto alta elevado elevada normal nuevo nueva anual nuevo
lunes martes miércoles jueves viernes sábado domingo enero febrero marzo abril mayo junio julio agosto
septiembre setiembre octubre noviembre diciembre semana semanas mes meses año años día días hora horas
vez veces noche tarde minuto minutos
derivación derivaciones derivado derivada derivar atención primaria centro salud familiar hospital
clínica consultorio cesfam urgencia urgencias servicio especialista especialistas evaluación evaluar
control controles consulta consultas solicitud solicita solicito favor paciente pacientes persona
personas familia equipo médico médica doctor doctora dr dra enfermera enfermero matrona técnico red
criterios exámenes examen laboratorio resultados resultado hallazgos informe epicrisis diagnóstico
diagnósticos motivo antecedentes alergias alergia medicamentos medicamento tratamiento tratamientos
indicaciones cita horario contacto teléfono correo rut run nombre edad dirección domicilio fecha fono
celular ficha apoyo trabajo jornada completa vive trabaja toma asiste escribir llamar coordinar
prefiere peso talla presión arterial refiere presenta niega necesita pide dice cuenta anoche cayó perdió
vomitó ingresa acude comenta relata reporta indica manifiesta sufre padece evoluciona persiste empeora
mejora aumenta disminuye continúa inicia comienza aparece nota siente experimenta describe menciona
requiere mantiene antecedente desde hasta tras sin con por para
dolor dolores pecho tórax torácico torácica precordial opresión opresivo molestia molestias mareo
mareos desmayo desmayos síncope palpitaciones palpitación taquicardia corazón cardíaco cardiaco soplo
hipertensión hipotensión cifras arritmia infarto angina disnea tos fiebre vómito vómitos náuseas
diarrea deposiciones melena sangre sangrado hemorragia abdomen abdominal estómago reflujo colon
gastritis úlcera hígado páncreas rodilla cadera hombro codo muñeca tobillo tobillos talón pie pies mano
manos dedo dedos pierna piernas brazo brazos cuello espalda lumbar cervical columna hueso huesos
fractura fracturas esguince luxación tendinitis artrosis artritis osteoporosis piel acné verrugas
lunar lunares mancha manchas erupción psoriasis dermatitis atópica eccema urticaria ampollas lesión
lesiones herida heridas picazón prurito rinitis alérgica alérgico asma bronquitis neumonía garganta
oído oídos audición zumbido visión vista ojo ojos miopía cataratas glaucoma diabetes colesterol
triglicéridos tiroides bocio hipotiroidismo hipertiroidismo anemia hemoglobina obesidad sobrepeso
depresión ansiedad angustia estrés ánimo sueño insomnio pánico crisis suicida suicidas suicidio ideas
ideación fatiga cansancio debilidad pérdida fuerza orina orinar incontinencia esfínter embarazo
menstruación deglución tragar dificultad hinchazón edema cefalea migraña convulsión convulsiones
cardiología traumatología dermatología gastroenterología psiquiatría psicología mental neurología
oftalmología otorrinolaringología urología ginecología endocrinología nefrología reumatología
inmunología oncología pediatría geriatría medicina interna cirugía kinesiología nutrición
fonoaudiología hematología neumología ecocardiograma electrocardiograma radiografía resonancia
ecografía tomografía endoscopia colonoscopia biopsia tamizaje certificado aptitud gimnasio plantillas
posoperatorio operado operada extrasístoles fármacos fármaco
crohn parkinson alzheimer down hashimoto graves raynaud addison cushing sjögren lupus
chile chileno chilena
hta dm epoc iam acv avc vih tac rnm ecg eco itu tdah tept toc tea imc
""") - NOMBRES - AMBIGUOS
