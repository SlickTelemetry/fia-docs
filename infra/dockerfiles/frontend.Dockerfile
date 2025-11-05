# syntax=docker/dockerfile:1.4
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml tsconfig.base.json ./
COPY apps/frontend/package.json apps/frontend/
COPY packages/common/package.json packages/common/

RUN npm install -g pnpm
RUN pnpm install --frozen-lockfile || pnpm install

COPY apps/frontend ./apps/frontend
COPY packages/common ./packages/common

RUN pnpm --filter frontend build

FROM node:20-alpine AS runner

WORKDIR /app

COPY --from=builder /app/apps/frontend/dist ./dist

EXPOSE 4173

CMD ["npx", "serve", "-s", "dist", "-l", "4173"]
