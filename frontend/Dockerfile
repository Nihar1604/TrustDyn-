# ==============================================================================
# Multi-stage Dockerfile for Live Telemetry Dashboard Frontend (React + Vite)
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Build Assets
# ------------------------------------------------------------------------------
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependency manifests
COPY package.json ./

# Install build dependencies
RUN npm install

# Copy application source code
COPY . .

# Build production bundle
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Serve via Nginx
# ------------------------------------------------------------------------------
FROM nginx:alpine AS runner

# Remove default nginx assets
RUN rm -rf /usr/share/nginx/html/*

# Copy built frontend assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy custom Nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose HTTP port
EXPOSE 80

# Healthcheck probe
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1/health || exit 1

# Launch web server in foreground
CMD ["nginx", "-g", "daemon off;"]
