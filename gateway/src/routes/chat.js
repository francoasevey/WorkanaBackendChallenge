const { Router } = require("express");
const { authenticateJWT } = require("../middleware/auth");
const { extractLimiter } = require("../middleware/rateLimit");
const { validateChat } = require("../middleware/validateChat");
const aiClient = require("../services/aiClient");

const router = Router();

// POST /api/chat — borde: auth → rate limit → validación → proxy al ai-service.
// El user_id se toma del JWT. La pertenencia del documento al usuario la valida el
// ai-service (dueño de la tabla documents); el gateway nunca toca tablas de IA.
router.post("/", authenticateJWT, extractLimiter, validateChat, async (req, res, next) => {
  try {
    const data = await aiClient.chat({
      documentId: req.body.document_id,
      question: req.body.question,
      userId: req.userId,
    });
    return res.json(data);
  } catch (err) {
    return next(err);
  }
});

module.exports = router;
