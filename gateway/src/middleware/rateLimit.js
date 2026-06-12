const rateLimit = require("express-rate-limit");
const config = require("../config");

// Rate limiting POR USUARIO (clave = userId del JWT; cae al IP si no hay auth).
// Token bucket básico, primera línea de control de costo/abuso (ai_design.md).
const extractLimiter = rateLimit({
  windowMs: config.rateLimitWindowMs,
  max: config.rateLimitMax,
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req) => req.userId || req.ip,
  handler: (_req, res) =>
    res.status(429).json({ error: { message: "Límite de requests excedido, reintentá más tarde" } }),
});

module.exports = { extractLimiter };
