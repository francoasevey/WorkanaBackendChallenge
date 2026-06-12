const { Router } = require("express");

const router = Router();

router.use("/auth", require("./auth")); // POST /api/auth/register, /api/auth/login
router.use("/extract", require("./extract")); // POST /api/extract → proxy ai-service
router.use("/chat", require("./chat")); // POST /api/chat → proxy ai-service (RAG)

module.exports = router;
