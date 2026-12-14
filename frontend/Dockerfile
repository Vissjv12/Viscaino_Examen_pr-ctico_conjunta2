# [DOCKER] Imagen ultraligera (~20 MB) con Nginx sirviendo la UI Web de PaperBoost
# y haciendo proxy inverso de `/api/*` hacia `backend:8000` (cero problemas de CORS
# y compilación instantánea sin descargar imágenes pesadas de SDKs).
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY web_ui /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
