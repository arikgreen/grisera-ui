FROM mcr.microsoft.com/playwright:v1.49.1-noble

WORKDIR /app

RUN npm init -y > /dev/null && npm install --silent @playwright/test@1.49.1 @types/node@22

ENTRYPOINT ["npx", "playwright", "test", "--config", "playwright.release-3.1.config.ts"]
