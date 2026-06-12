const config = require("../config");

// Validación de input del proxy /api/extract: tipo y tamaño máximo de content.
function validateExtract(req, res, next) {
  const { content } = req.body || {};

  if (typeof content !== "string" || content.trim().length === 0) {
    return res
      .status(400)
      .json({ error: { message: "`content` debe ser un string no vacío" } });
  }

  if (content.length > config.maxContentLength) {
    return res.status(413).json({
      error: { message: `content excede el máximo de ${config.maxContentLength} caracteres` },
    });
  }

  next();
}

module.exports = { validateExtract };
