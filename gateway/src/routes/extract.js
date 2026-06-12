const { Router } = require("express");
const { authenticateJWT } = require("../middleware/auth");
const { extractLimiter } = require("../middleware/rateLimit");
const { validateExtract } = require("../middleware/validateExtract");
const aiClient = require("../services/aiClient");

const router = Router();

// POST /api/extract — borde: auth → rate limit → validación → proxy al ai-service.
// El user_id se toma del JWT (req.userId), nunca del body del cliente.
router.post("/", authenticateJWT, extractLimiter, validateExtract, async (req, res, next) => {
  try {
    const data = await aiClient.extract({
      content: req.body.content,
      userId: req.userId,
      schemaHint: req.body.schema_hint,
    });
    return res.json(data);
  } catch (err) {
    return next(err);
  }
});

module.exports = router;
