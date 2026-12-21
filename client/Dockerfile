FROM nginx:1.27-alpine

ENV AUTH_UPSTREAM=http://auth:8000
ENV CATEGORY_UPSTREAM=http://product_category:8001
ENV PRODUCT_UPSTREAM=http://product:8002
ENV NGINX_RESOLVER=127.0.0.11
ENV NGINX_ENVSUBST_FILTER=^(AUTH_UPSTREAM|CATEGORY_UPSTREAM|PRODUCT_UPSTREAM|NGINX_RESOLVER)$

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY env.js /usr/share/nginx/html/env.js
COPY app.js /usr/share/nginx/html/app.js

EXPOSE 80
