FROM node:20-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm install

FROM node:20-alpine AS builder
WORKDIR /app

# NEXT_PUBLIC_* vars must be available at build time (next build bakes them into JS bundles).
# Pass from docker-compose build.args → ARG → ENV so they are available during `npm run build`.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ARG NEXT_PUBLIC_FRIGATE_URL=/frigate
ARG NEXT_PUBLIC_FRIGATE_WS_URL=ws://localhost:5000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_FRIGATE_URL=$NEXT_PUBLIC_FRIGATE_URL
ENV NEXT_PUBLIC_FRIGATE_WS_URL=$NEXT_PUBLIC_FRIGATE_WS_URL

COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
# FRIGATE_INTERNAL_URL is read at server startup (rewrites in next.config.mjs),
# so it's a runtime env var — set via docker-compose environment:, not build args.
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
EXPOSE 3000
CMD ["node", "server.js"]
