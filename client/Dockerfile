FROM nginx:1.27-alpine

ENV BASE_URL=http://34.46.127.84
ENV VITE_API_URL=$BASE_URL/v1.0

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY env.js /usr/share/nginx/html/env.js
COPY app.js /usr/share/nginx/html/app.js
COPY docker-entrypoint.sh /docker-entrypoint.d/40-env.sh
RUN chmod +x /docker-entrypoint.d/40-env.sh

EXPOSE 80
