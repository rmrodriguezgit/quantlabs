# LAYA Observer

FastMCP 3.4.4 matches the existing Harness runtime. This separate stdio server exposes five aggregate metric tools and three restricted host queries. Every capability rejects arguments. Model-selected file reads, financial tools and arbitrary commands are unavailable. Do not connect the existing broad Harness tool registry to this server.

Run with the dedicated observer launcher. It removes supplementary groups, exposes no Docker socket and hides project, runtime and private data using a systemd sandbox. MCP starts on demand over stdio. No HTTP endpoint is opened.

Audit records contain tool name, time, request identifier and outcome. Protocol-level invalid requests are rejected by FastMCP before invocation.

Docker inventory, sanitized logs and Git status require the restricted host collector. Deployed after explicit approval of the root collector. Model orchestration and a dashboard are future work.

Disk metrics cover the root filesystem only. GPU unavailability is returned explicitly. Framework logs are disabled because validation errors can contain rejected arguments. No environment files or financial contents were read to implement these policies.

## Restricted host collector

The root-owned broker exposes only fixed operations through a Unix socket restricted to the observer group. Docker inventory covers quantlab_ollama, quantlab_llm and quant-ai-laya. No mounts, environment, commands or financial containers are returned. Logs cover only Ollama, at most 100 lines over ten minutes, and return severity counts with all source text discarded. Git returns only a count of changed entries under laya/, including untracked entries. No filenames or diffs are exposed.

Audit events are fsynced to /var/log/quantlabs-observer/events.jsonl, root-owned mode 0600. Observer calls fail closed if audit recording is unavailable. The observer cannot read, truncate or overwrite this log. Root administrators can modify it. This is not external immutable storage. Invalid MCP protocol arguments are rejected before tool execution and are not audit events. Broker requests use bounded input, output and execution time. The broker has Docker privileges and is part of the trusted computing base. It never accepts commands, paths, service names or output text from the model.


## Dashboard and orchestration

The Vite/React dashboard at /dashboard/ uses the admin-only /observer-api/ endpoint. The previous dashboard remains at /dashboard/legacy/. Harness exposes an authenticated adapter at /v1/observer/status and /v1/observer/jobs, supporting its existing session cookie or bearer token.

The API runs as quantlabs-observer through a systemd-activated Unix socket owned by root and group lxd, mode 0660, shared with Nginx. The API independently verifies the session and admin role with the existing auth service. Network access is restricted to the Docker subnet. Its default internal addresses are 172.18.0.5 for auth and 172.18.0.14 for Ollama. Update OBSERVER_AUTH and OBSERVER_OLLAMA if Docker reassigns these addresses.

There are separate CPU and GPU worker processes, a multiprocessing manager, bounded queues and asynchronous I/O with a four-request telemetry limit. Ollama uses up to eight CPU threads. CPU is the default. GPU admission checks free VRAM and utilization, waits up to 120 seconds, and serializes this API's GPU jobs. External CUDA/Jupyter/llama-server consumers do not share this queue. The memory check is advisory and cannot guarantee exclusion against external allocations.

Inference uses the same eight MCP tools with a strict name/argument allowlist, at most three model rounds, and at most eight tool calls per round. No financial Harness tools are delegated. Jobs and responses are held in memory, scoped to the authenticated user, and pruned after one hour during submission. Restarts clear history. Audit storage remains persistent and root-protected.

Deployment verification covered thirteen unit tests, a successful real Ollama CPU inference with MCP evidence, Nginx configuration validation, Harness health, and anonymous access rejection. The authenticated browser session still requires user login for visual end-to-end verification.
