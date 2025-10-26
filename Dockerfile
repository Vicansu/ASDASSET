### Build stage for frontend
FROM node:18-alpine AS frontend_builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

### Backend stage
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates && rm -rf /var/lib/apt/lists/*

# Copy backend code
COPY server/ ./server
# Copy built frontend
COPY --from=frontend_builder /app/dist ./frontend_dist

WORKDIR /app/server
RUN pip install --no-cache-dir -r requirements.txt

# Expose port
EXPOSE 8000
ENV OPENAI_MODEL=gpt-4o-mini
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"] 
