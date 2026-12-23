# Resultados

## Las 40 derivaciones etiquetadas

| Métrica | Componente | Regla simple | Respaldo (IA caída) | Todo a revisión |
|---|---|---|---|---|
| Costo medio por derivación (principal, menor es mejor) | 0.00 | 1.77 | 0.53 | 1.00 |
| Urgentes clasificadas Regular | 0 de 8 | 2 de 8 | 0 de 8 | 0 de 8 |
| Urgentes en salida segura (Urgente o revisión) | 8 de 8 | 6 de 8 | 8 de 8 | 8 de 8 |
| Resueltas sin pasar a «Revisión humana» en urgencia | 40 de 40 | 40 de 40 | 31 de 40 | 0 de 40 |
| Urgencia exacta (sobre las resueltas) | 40 de 40 | 21 de 40 | 23 de 31 | 0 de 0 |
| Urgencia exacta (sobre todas) | 40 de 40 | 21 de 40 | 23 de 40 | 0 de 40 |
| Especialidad correcta | 40 de 40 | 37 de 40 | 38 de 40 | 5 de 40 |

## Matriz de urgencia: componente (filas = real)

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| Urgente | 8 | 0 | 0 | 0 |
| Preferente | 0 | 14 | 0 | 0 |
| Regular | 0 | 0 | 18 | 0 |

## Matriz de urgencia: regla simple (filas = real)

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| Urgente | 6 | 0 | 2 | 0 |
| Preferente | 4 | 5 | 5 | 0 |
| Regular | 4 | 4 | 10 | 0 |

## Aciertos exactos de urgencia por especialidad real

| Especialidad | n | Componente | Regla simple |
|---|---|---|---|
| Cardiología | 8 | 8 | 4 |
| Dermatología | 6 | 6 | 3 |
| Gastroenterología | 7 | 7 | 3 |
| Otra | 5 | 5 | 4 |
| Salud mental | 5 | 5 | 1 |
| Traumatología | 9 | 9 | 6 |

## Señales de alarma

De 11 etiquetadas con señal de alarma, 10 quedan en la cola de revisión. Fuera de la cola: DER-058.

## 30 casos difíciles (parafraseados, negados, ambiguos, vacíos)

| Métrica | Componente | Regla simple |
|---|---|---|
| Costo medio por derivación (principal, menor es mejor) | 0.27 | 12.57 |
| Urgentes clasificadas Regular | 0 de 15 | 10 de 15 |
| Urgentes en salida segura (Urgente o revisión) | 15 de 15 | 3 de 15 |
| Resueltas sin pasar a «Revisión humana» en urgencia | 15 de 30 | 30 de 30 |
| Urgencia exacta (sobre las resueltas) | 14 de 15 | 6 de 30 |
| Urgencia exacta (sobre todas) | 22 de 30 | 6 de 30 |

## 30 textos nuevos (escritos después de las reglas)

| Métrica | Componente | Regla simple |
|---|---|---|
| Costo medio por derivación (principal, menor es mejor) | 0.77 | 6.97 |
| Urgentes clasificadas Regular | 0 de 18 | 9 de 18 |
| Urgentes en salida segura (Urgente o revisión) | 18 de 18 | 6 de 18 |
| Resueltas sin pasar a «Revisión humana» en urgencia | 7 de 30 | 30 de 30 |
| Urgencia exacta (sobre las resueltas) | 7 de 7 | 12 de 30 |
| Urgencia exacta (sobre todas) | 7 de 30 | 12 de 30 |

## Las 120 derivaciones

- Propuestas: Regular 54, Preferente 42, Urgente 24
- En cola de revisión: 45
- Contenido clínico distinto (sin frases administrativas ni datos personales): 49 textos; 40 de ellos aparecen entre las 40 etiquetadas.
- Largo medio de lo que se enviaría a un modelo: 79 caracteres.
- Explicación más larga: 17 palabras.
