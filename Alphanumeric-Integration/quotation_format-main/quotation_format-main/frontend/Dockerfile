
FROM node:22-alpine AS build

WORKDIR /frontend

ARG VITE_API_URL=http://localhost:8001
ARG VITE_B2B_URL=http://localhost:8080

ENV VITE_API_URL=$VITE_API_URL
ENV VITE_B2B_URL=$VITE_B2B_URL

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

RUN npm run build

FROM nginx:1.28-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /frontend/dist /usr/share/nginx/html

EXPOSE 80
