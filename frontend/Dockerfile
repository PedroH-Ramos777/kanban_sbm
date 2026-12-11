# ==============================================================================
# frontend/Dockerfile — Build React/Vite + Servidor Nginx
# ==============================================================================

FROM node:22-alpine AS build

WORKDIR /app

COPY package*.json ./
# Usa `npm ci` se houver package-lock.json; caso contrário usa `npm install`
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .
RUN npm run build

FROM nginx:alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
