FROM nginx:1.27-alpine

ARG VITE_API_URL=https://<your-frontend-service>.onrender.com
ENV VITE_API_URL=${VITE_API_URL}

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html
COPY styles.css /usr/share/nginx/html/styles.css
COPY app.js /usr/share/nginx/html/app.js
RUN printf 'window.__ENV__ = { VITE_API_URL: "%s" };\n' "${VITE_API_URL}" > /usr/share/nginx/html/env.js

EXPOSE 80
