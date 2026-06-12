const jwt = require("jsonwebtoken");
const config = require("../config");

// Valida el Bearer token y adjunta req.userId (UUID del payload). Protege /api/extract.
function authenticateJWT(req, res, next) {
  const header = req.headers.authorization || "";
  const [scheme, token] = header.split(" ");

  if (scheme !== "Bearer" || !token) {
    return res
      .status(401)
      .json({ error: { message: "Falta o está mal formado el header Authorization" } });
  }

  try {
    const payload = jwt.verify(token, config.jwtSecret);
    req.userId = payload.sub;
    next();
  } catch {
    return res.status(401).json({ error: { message: "Token inválido o expirado" } });
  }
}

module.exports = { authenticateJWT };
