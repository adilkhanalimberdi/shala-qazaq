# syntax=docker/dockerfile:1
# Build context: repository root (needs infra/Caddyfile).
FROM node:25-alpine AS build
WORKDIR /web
COPY apps/survey-web/package.json apps/survey-web/package-lock.json apps/survey-web/.npmrc ./
RUN npm ci
COPY apps/survey-web/ ./
RUN npm run build

FROM caddy:2-alpine
COPY infra/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /web/dist /srv
