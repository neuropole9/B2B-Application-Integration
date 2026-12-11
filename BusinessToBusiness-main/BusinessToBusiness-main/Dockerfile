FROM node:24-alpine AS frontend-build
WORKDIR /frontend
ARG VITE_CLERK_PUBLISHABLE_KEY
ENV VITE_CLERK_PUBLISHABLE_KEY=$VITE_CLERK_PUBLISHABLE_KEY
ARG VITE_QUOTATIONS_APP_URL=http://localhost:5174
ENV VITE_QUOTATIONS_APP_URL=$VITE_QUOTATIONS_APP_URL
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY Images/ ./Images/
COPY --from=frontend-build /frontend/dist ./static
RUN chmod +x scripts/start.sh
EXPOSE 8080
CMD ["./scripts/start.sh"]
