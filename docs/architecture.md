# Architecture foundation

The frontend and backend are separate applications. Business workflows and integration choices await the functional specification (FS).

- `frontend/src/app` is reserved for application-level composition; `components/ui` for shared UI; `features` for shipment, agent, journey and alert screens; `services` for API clients; `types` for shared types; and `assets/branding` and `styles` for visual resources. The current entry point renders a placeholder only.
- `backend/app/api` can hold future route modules; `core` shared configuration; `features` shipment, investigation and agent functionality; `integrations` external adapters; `models` domain or persistence models; `schemas` API contracts; and `services` shared application services. `main.py` exposes only a health endpoint. `backend/tests` is reserved for future tests.
- Future agent orchestration could live in `features/agent`, with RAG and memory modules alongside it or in dedicated services after the FS defines their boundaries. Storage, providers and implementation are undecided.
- `docs` holds project documentation. No SAP integration or business logic is implemented.
