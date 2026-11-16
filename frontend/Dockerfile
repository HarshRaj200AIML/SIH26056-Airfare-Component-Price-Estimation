# Production frontend image: build the Vite bundle, serve it from nginx with an SPA fallback and a
# same-origin /api proxy. Build context is the REPOSITORY ROOT:
#   docker build -f frontend/Dockerfile -t sih26056-frontend .
# The bundle must be built with an EMPTY VITE_API_BASE_URL so requests stay same-origin and nginx
# forwards them to the API service (see frontend/nginx.conf).

FROM node:22-alpine AS build
WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
# Same-origin deployment: no absolute API URL is baked into the bundle.
ENV VITE_API_BASE_URL=""
RUN npm run build

FROM nginx:1.27-alpine AS runtime
RUN rm -f /etc/nginx/conf.d/default.conf
COPY frontend/nginx.conf /etc/nginx/conf.d/app.conf
COPY --from=build /app/dist /usr/share/nginx/html

# The container only needs to bind port 80; drop the master-process privilege it does not need.
RUN touch /var/run/nginx.pid \
    && chown -R nginx:nginx /var/run/nginx.pid /var/cache/nginx /usr/share/nginx/html

EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
