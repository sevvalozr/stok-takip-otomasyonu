FROM node:26.15.1-alpine AS deps
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM deps AS build
COPY . .
# Adres göreli olduğundan aynı imaj her alan adında çalışır
ENV NEXT_PUBLIC_API_URL=/api NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:26.15.1-alpine
# npm çalışırken gerekmez; açık yüzeyini küçültmek için çıkarılır
RUN apk upgrade --no-cache && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /opt/yarn*
WORKDIR /web
COPY --from=build /web/.next/standalone ./
COPY --from=build /web/.next/static ./.next/static
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000 NEXT_TELEMETRY_DISABLED=1
USER node
CMD ["node", "server.js"]
