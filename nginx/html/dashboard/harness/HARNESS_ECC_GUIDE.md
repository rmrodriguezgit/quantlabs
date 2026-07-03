# Guia practica de Harness + ECC

Harness es el centro operativo de QuantLabs. ECC es la capa de workflows que ayuda a convertir una solicitud en un proceso repetible: diagnostico, agente recomendado, contexto, herramientas, memoria, evidencia y verificacion.

## Como pensar Harness

Usa Harness como una consola de trabajo, no como un chat generico.

1. Elige un modo de trabajo.
2. Escribe el objetivo en lenguaje natural.
3. Adjunta archivos si necesitas evidencia documental.
4. Revisa la respuesta y pide continuar, verificar, implementar o convertir en checklist.
5. Abre ECC cuando quieras formalizar el flujo como workflow reutilizable.

## Modos principales

| Modo | Para que sirve | Agente recomendado |
|---|---|---|
| Plan general | Convertir ideas ambiguas en plan ejecutable | planner |
| ECC / workflow | Disenar procesos reutilizables con memoria y verificacion | planner |
| ESCOLA / OCEAN | Analisis curricular, pedagogico y matrices de integracion | planner |
| Finance | Analisis financiero general, escenarios y riesgo | finance |
| Polymarket | Senales BTC Up/Down 5m/15m, filtros y Kelly conservador | polymrkt |
| Programar / servidor | Cambios tecnicos, UI, APIs, Docker, Ubuntu, deploy | codex4u |
| Validar / auditar | Riesgos, pruebas, logs, seguridad y evidencia de cierre | validation |
| Investigar | Busqueda, sintesis, comparacion y fuentes | research |
| Documentos | Analizar archivos adjuntos y extraer evidencia | file_analyst |

## Ejemplos precisos

### ESCOLA / OCEAN

```
Analiza LAR105. Interpreta LAR como programa, 1 como semestre y 05 como clave de materia. Integra temas y subtemas con las demas materias del semestre. Separa evidencia documental de inferencia pedagogica.
```

```
Disena un flujo ESCOLA + OCEAN donde ESCOLA recupera la ficha oficial y OCEAN genera analisis critico, matriz integradora, actividades y evidencias.
```

### ECC

```
Usa ECC agentic-engineering para convertir ESCOLA + OCEAN en un workflow reusable. Incluye roles, memoria, herramientas, handoffs, verificacion y metricas de exito.
```

```
Aplica verification-loop a la mejora de ESCOLA. Dime que fue verificado, que falta probar y que evidencia debe quedar guardada.
```

### Polymarket

```
Genera senal coordinada BTC Up/Down 5m y 15m. Incluye precio a superar, cotizacion actual, prediccion de cierre, probabilidad, filtros, Kelly conservador y decision NO TRADE/UP/DOWN.
```

```
Audita por que la ultima senal dio NO TRADE. Explica que filtros bloquearon la entrada y si conviene ajustar 5m, 15m o ambos.
```

### Finance

```
Analiza BTC/USDT. Dame tesis, escenario base, escenario alcista, escenario bajista, invalidacion, riesgo y decision operativa.
```

```
Compara estos activos y ordenalos por oportunidad, riesgo, liquidez y claridad de senal.
```

### Programar / servidor

```
Revisa por que ESCOLA da 502. Audita ruta, API, logs, contenedor, Nginx y dame correccion minima con verificacion y rollback.
```

```
Simplifica la UI de Harness sin perder memoria de chats, adjuntos, proyectos, agentes y diagnostico operativo.
```

### Validar / auditar

```
Audita esta mejora antes de cerrarla. Lista bugs probables, riesgos, pruebas faltantes, logs a revisar y criterio de aceptacion.
```

### Documentos

```
Analiza el archivo adjunto. Dame resumen ejecutivo, evidencias, riesgos, conclusiones y plan de accion. Separa cita documental de inferencia.
```

## Cuando usar ECC en vez del chat normal

Usa el chat normal para una tarea directa.

Usa ECC cuando quieras:

1. Convertir una forma de trabajo en proceso repetible.
2. Evitar que un componente contamine a otro.
3. Definir agentes, memoria, herramientas y evidencia.
4. Crear una matriz, checklist o workflow reusable.
5. Auditar un sistema antes de desplegar cambios.

## Reglas de oro

1. Para ESCOLA/OCEAN, pide siempre separar evidencia documental de inferencia pedagogica.
2. Para Polymarket, pide siempre filtros, liquidez, edge, Kelly y razon de NO TRADE.
3. Para servidor/UI, pide siempre verificacion, logs, rollback y cache.
4. Para documentos, adjunta el archivo y pide evidencia trazable.
5. Para trabajos largos, pide continuar dentro del mismo chat para conservar contexto.
