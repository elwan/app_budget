FROM mcr.microsoft.com/playwright:v1.65.2-jammy

WORKDIR /e2e
COPY package.json package-lock.json* ./
RUN npm ci || npm install
COPY . .
CMD ["npx", "playwright", "test"]
