const { Pool } = require("pg");
const config = require("./config");

// El gateway es dueño SOLO de la tabla `users`. Comparte la instancia Postgres con el
// ai-service (que es dueño de documents/extractions/...), nunca su lógica ni sus tablas.
const pool = new Pool({ connectionString: config.databaseUrl });

module.exports = {
  query: (text, params) => pool.query(text, params),
  pool,
};
