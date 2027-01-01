# Build context is ./frontend (see compose.prod.yml).
FROM node:26-alpine AS build
RUN npm install -g pnpm@12.29.0
WORKDIR /web
COPY package.json pnpm-*.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm exec vite build

FROM caddy:2-alpine
COPY --from=build /web/dist /srv/web
