FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
FROM node:22-bookworm-slim
WORKDIR /app
COPY --from=build /app/.output ./.output
ENV NITRO_PORT=3100 NITRO_HOST=0.0.0.0
CMD ["node", ".output/server/index.mjs"]
