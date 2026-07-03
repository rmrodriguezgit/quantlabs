# QuantLabs App Map for CasaOS

CasaOS debe ver cada componente como una app operativa, mientras Harness/ECC
lo ve como una herramienta invocable.

| Componente | Rol en Harness/ECC | Rol en CasaOS | Concurrencia |
| --- | --- | --- | --- |
| Harness | Centro de mando, memoria y router | App critica siempre activa | Coordina todos |
| ECC | Protocolo de coordinacion y planes | App/servicio auxiliar | Puede operar con todos |
| ESCOLA | Analisis curricular y pedagogico | App academica | Independiente |
| OCEAN | Agentes cognitivos y razonamiento | App cognitiva | Independiente |
| Research Notebook | Investigacion, evidencia y notebooks | App de investigacion | Independiente |
| Documents | Lectura/generacion documental | App documental | Independiente |
| Polymarket | Senales, auditoria y ejecucion controlada | App financiera | Independiente |
| Finance | Datos, modelos y reportes | App financiera | Independiente |
| Ollama | LLM local | Servicio base | Compartido |
| Postgres | Persistencia estructurada | Servicio base | Compartido |
| Redis | Cache, colas, sesiones | Servicio base | Compartido |
| MinIO | Objetos, documentos, datasets | Servicio base | Compartido |
| Grafana | Observabilidad | App de monitoreo | Compartido |
| Prometheus | Metricas | Servicio de monitoreo | Compartido |

## Patron para nuevas apps

Cada nueva app de QuantLabs debe declarar:

1. nombre humano;
2. ruta publica;
3. contenedor o compose;
4. healthcheck;
5. variables `.env`;
6. volumenes;
7. dependencia de servicios base;
8. herramienta Harness que la invoca;
9. evidencia que genera;
10. politica de memoria/sesion.

## Ejemplo

```yaml
name: ESCOLA
public_route: /escola/
compose_project: quantlabs-escola
health: /harness-api/v1/escola/health
depends_on:
  - harness
  - ollama
  - postgres
harness_tool: escola.curricular_analysis
memory_scope: independent_chat
evidence:
  - academic_document
  - inferred_pedagogy
```

## Principio de independencia

CasaOS puede reiniciar OCEAN sin borrar chats de ESCOLA. Harness puede abrir
un flujo paralelo OCEAN + ESCOLA sin que Polymarket herede contexto academico.

La independencia se conserva con:

- namespaces de chat por modulo;
- memoria separada por agente;
- `conversation_id` por componente;
- logs y metricas centralizados;
- healthchecks individuales;
- handoff explicito por ECC.
