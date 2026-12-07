# Etapa 1: Build de la aplicación Vite con Node
# El contexto de build es la raíz del monorepo: el lockfile y pnpm-workspace.yaml
# (que habilita el build de esbuild) viven allí.
FROM node:20-alpine AS build

WORKDIR /app

# Versión fija de pnpm: una versión nueva puede cambiar cómo lee la configuración.
RUN corepack enable && corepack prepare pnpm@12.6.0 --activate

# Argumentos de compilación para Vite
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ARG VITE_AGENT_BASE_URL=http://localhost:8091
ENV VITE_AGENT_BASE_URL=$VITE_AGENT_BASE_URL

# Copiar manifiestos e instalar solo las dependencias de la web
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile --filter sms-sentinel-web

# Copiar código fuente y compilar
COPY apps/web apps/web
# Ejemplos compartidos que la web importa desde la raíz del repo
COPY resources/example resources/example
RUN pnpm --filter sms-sentinel-web build

# Etapa 2: Servidor Web Nginx ligero
FROM nginx:alpine AS runner

COPY --from=build /app/apps/web/dist /usr/share/nginx/html
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
