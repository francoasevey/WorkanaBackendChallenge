const { Router } = require("express");
const bcrypt = require("bcryptjs");
const jwt = require("jsonwebtoken");
const config = require("../config");
const { createUser, findByEmail } = require("../services/userService");

const router = Router();

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// POST /api/auth/register
router.post("/register", async (req, res, next) => {
  try {
    const { email, password } = req.body || {};
    if (!EMAIL_RE.test(email || "") || typeof password !== "string" || password.length < 8) {
      return res.status(400).json({
        error: { message: "email válido y password (mínimo 8 caracteres) requeridos" },
      });
    }
    const user = await createUser(email, password);
    return res.status(201).json({ id: user.id, email: user.email, created_at: user.created_at });
  } catch (err) {
    if (err.code === "23505") {
      return res.status(409).json({ error: { message: "El email ya está registrado" } });
    }
    return next(err);
  }
});

// POST /api/auth/login
router.post("/login", async (req, res, next) => {
  try {
    const { email, password } = req.body || {};
    if (!email || !password) {
      return res.status(400).json({ error: { message: "email y password requeridos" } });
    }
    const user = await findByEmail(email);
    if (!user || !(await bcrypt.compare(password, user.password_hash))) {
      return res.status(401).json({ error: { message: "Credenciales inválidas" } });
    }
    const token = jwt.sign({ sub: user.id, email: user.email }, config.jwtSecret, {
      expiresIn: config.jwtExpiresIn,
    });
    return res.json({ token, token_type: "Bearer" });
  } catch (err) {
    return next(err);
  }
});

module.exports = router;
