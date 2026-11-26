# syntax=docker/dockerfile:1.7
# Sitio público de SIGA (presentación del producto), independiente de la suite.
# No requiere backend: sirve archivos estáticos y enlaza a la suite por SIGA_SUITE_URL.
FROM nginx:1.27-alpine
COPY services/siga-web/ /usr/share/nginx/html/
COPY deploy/nginx/siga-web.conf /etc/nginx/conf.d/default.conf
COPY deploy/docker/siga-web-config.sh /docker-entrypoint.d/40-siga-config.sh
RUN chmod +x /docker-entrypoint.d/40-siga-config.sh
ENV SIGA_SUITE_URL=http://localhost:8080/
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD wget --spider -q http://127.0.0.1:8080/ || exit 1
