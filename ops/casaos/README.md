# QuantLabs + CasaOS Ops Layer

Este paquete prepara una rama `feature/casaos-ops-layer` para integrar CasaOS
como capa operativa de QuantLabs, no como reemplazo de Harness, ECC, ESCOLA,
OCEAN, Research Notebook, Documents ni Polymarket.

## Decision de arquitectura

CasaOS debe operar debajo de Harness:

```text
Usuario
  |
  v
Harness / ECC
  |        \
  |         -> flujos, agentes, memoria, herramientas, concurrencia
  v
QuantLabs services
  |
  v
Docker Engine
  |
  v
CasaOS Ops Layer
```

CasaOS administra estado operativo:

- contenedores
- logs
- recursos de CPU, RAM y disco
- volumenes
- arranque, paro y reinicio de servicios

Harness/ECC administra inteligencia de trabajo:

- ruteo entre agentes
- sesiones y memoria
- prompts canonicos
- workflows paralelos
- llamadas a ESCOLA, OCEAN, notebooks, documentos y finanzas
- auditoria de respuestas y evidencias

## Rutas recomendadas

```text
https://quantlabs.site/                 sitio principal
https://quantlabs.site/dashboard/       dashboard QuantLabs
https://quantlabs.site/dashboard/ops/   centro operativo QuantLabs
https://quantlabs.site/harness/         Harness como centro de mando
https://quantlabs.site/ecc/             ECC para coordinacion
https://quantlabs.site/escola/          ESCOLA independiente
https://quantlabs.site/ocean/           OCEAN independiente
https://quantlabs.site/notebooks/       Research Notebook
https://quantlabs.site/documents/       Documents
https://quantlabs.site/ops/             CasaOS protegido por Nginx/Auth
```

## Regla importante

No expongas CasaOS directo a Internet sin una capa de autenticacion externa.
El camino seguro es:

1. instalar CasaOS solo despues de validar puertos del host;
2. mantener Nginx como entrada publica;
3. publicar CasaOS atras de `/ops/`;
4. restringir `/ops/` por allowlist, autenticacion o Cloudflare Access;
5. conservar Harness como el centro de decisiones.

## Evolucion mas potente para QuantLabs

La evolucion de mas valor no es "QuantLabs dentro de CasaOS". Es:

```text
Harness como cockpit
ECC como protocolo de coordinacion
CasaOS como panel operacional
Docker Compose como unidad desplegable
Nginx/Auth como frontera publica
```

Eso permite empaquetar cada capacidad como app operable:

- ESCOLA
- OCEAN
- Polymarket
- Research Notebook
- Documents
- Finance
- OCR
- CRM
- Grafana/Prometheus
- Ollama/Open WebUI
- MinIO
- Postgres/Redis

Cada modulo mantiene independencia y puede correr en paralelo, pero Harness
puede abrir, monitorear y coordinar los flujos desde un solo lugar.

## Archivos incluidos

- `scripts/casaos_ops_layer.sh`: preflight e instalacion controlada.
- `nginx/casaos-ops-location.conf`: ejemplo de proxy `/ops/`.
- `nginx/html/dashboard/ops/index.html`: pagina local de centro operativo.
- `docs/quantlabs-casaos-apps.md`: mapa de apps y responsabilidades.
