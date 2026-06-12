const bcrypt = require("bcryptjs");
const { query } = require("../db");

// Acceso aislado a la tabla `users` (único dominio del gateway en la DB).
// El id lo genera Postgres con gen_random_uuid() (PG13+), igual que el lado Python.

async function createUser(email, password) {
  const passwordHash = await bcrypt.hash(password, 10);
  const result = await query(
    `INSERT INTO users (id, email, password_hash)
     VALUES (gen_random_uuid(), $1, $2)
     RETURNING id, email, created_at`,
    [email, passwordHash]
  );
  return result.rows[0];
}

async function findByEmail(email) {
  const result = await query(
    "SELECT id, email, password_hash FROM users WHERE email = $1",
    [email]
  );
  return result.rows[0] || null;
}

module.exports = { createUser, findByEmail };
