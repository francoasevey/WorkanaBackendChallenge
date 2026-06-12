require("dotenv").config();

module.exports = {
  port: Number(process.env.PORT) || 8080,
  jwtSecret: process.env.JWT_SECRET || "change_me",
  jwtExpiresIn: process.env.JWT_EXPIRES_IN || "1h",
  aiServiceUrl: process.env.AI_SERVICE_URL || "http://ai-service:8000",
  databaseUrl: process.env.DATABASE_URL,
  // Validación de input
  maxContentLength: Number(process.env.MAX_CONTENT_LENGTH) || 100_000, // chars
  // Rate limiting por usuario
  rateLimitWindowMs: Number(process.env.RATE_LIMIT_WINDOW_MS) || 60_000,
  rateLimitMax: Number(process.env.RATE_LIMIT_MAX) || 20,
};
