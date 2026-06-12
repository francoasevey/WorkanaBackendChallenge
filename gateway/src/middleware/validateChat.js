const config = require("../config");

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Validación de input de /api/chat: document_id (UUID) y question (string acotado).
function validateChat(req, res, next) {
  const { document_id, question } = req.body || {};

  if (typeof document_id !== "string" || !UUID_RE.test(document_id)) {
    return res
      .status(400)
      .json({ error: { message: "`document_id` debe ser un UUID válido" } });
  }
  if (typeof question !== "string" || question.trim().length === 0) {
    return res
      .status(400)
      .json({ error: { message: "`question` debe ser un string no vacío" } });
  }
  if (question.length > config.maxContentLength) {
    return res.status(413).json({
      error: { message: `question excede el máximo de ${config.maxContentLength} caracteres` },
    });
  }
  next();
}

module.exports = { validateChat };
