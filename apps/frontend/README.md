# Frontend App

React/Vite single-page application that drives document upload, review, and extraction workflows for the AI Extractor platform.

## Prerequisites
- Node.js 18+
- pnpm 8+

If you plan to run the entire stack with Docker Compose, the frontend container is already defined in `infra/docker-compose.yml`. For local development, follow the steps below.

## Environment Variables
Copy the example file and adjust the backend URL if necessary:

```bash
cp .env.example .env
```

- `VITE_API_BASE_URL` – Base REST/WebSocket URL for the backend (defaults to `http://localhost:8000/api/v1`).

## Install & Run
```bash
pnpm install
pnpm dev         # Vite dev server on http://localhost:5173
```

To target a backend running inside Docker, keep the default API base (`localhost:8000`). When the backend runs on a different host/port, update `VITE_API_BASE_URL` accordingly.

## Production Build
```bash
pnpm build       # Outputs to dist/
pnpm preview     # Serves the production build on http://localhost:4173
```

## Testing & Linting
- Unit/component tests: `pnpm test`
- ESLint: `pnpm lint`

## Project Structure
```text
apps/frontend/
├─ src/
│  ├─ components/         # Shared UI primitives (modal, forms, layout blocks)
│  ├─ features/           # Feature flows (ingest queue, document review, progress)
│  ├─ pages/              # Route-level screens that compose feature modules
│  ├─ services/           # Axios API client and websocket helpers
│  ├─ store/              # Zustand stores for app state
│  ├─ types/              # Shared TypeScript types
│  ├─ App.tsx             # Root component + router shell
│  ├─ main.tsx            # Application bootstrap
│  └─ index.css           # Global Tailwind layers
├─ vite.config.ts         # Vite configuration with env injection
├─ tailwind.config.cjs    # Tailwind design system settings
├─ postcss.config.cjs     # PostCSS pipeline configuration
├─ package.json           # Frontend workspace manifest
└─ tsconfig.json          # TypeScript compiler options for the app
```

Refer to the root `README.md` for end-to-end setup instructions, including Docker-based workflows and backend prerequisites.
