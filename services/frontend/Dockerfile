FROM nginx:alpine

# The base image lags Alpine security fixes (busybox HIGH CVEs); upgrade
# OS packages at build time so the Trivy HIGH gate scans patched packages.
RUN apk upgrade --no-cache

# nginx.conf is a template: __API_UPSTREAM__ is substituted at container start
# from API_UPSTREAM (default api:8000 for Docker Compose; Kubernetes overlays
# set it to the environment's API service, e.g. api-dev...svc.cluster.local:8000).
COPY nginx.conf /etc/nginx/nginx.conf.template
ENV API_UPSTREAM=api:8000
COPY index.html app.js styles.css /usr/share/nginx/html/

RUN chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx /var/log/nginx /etc/nginx/conf.d \
    && touch /tmp/nginx.pid \
    && chown nginx:nginx /tmp/nginx.pid

USER nginx
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1

CMD ["sh", "-c", "sed \"s|__API_UPSTREAM__|${API_UPSTREAM}|g\" /etc/nginx/nginx.conf.template > /tmp/nginx.conf && exec nginx -c /tmp/nginx.conf -g 'daemon off;'"]
