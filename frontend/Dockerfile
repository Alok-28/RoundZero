FROM node:20-alpine
WORKDIR /app
RUN chown node:node /app
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci
COPY --chown=node:node . .
EXPOSE 5173
# Local demo image: Vite dev server reads VITE_* public config at runtime from compose.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
