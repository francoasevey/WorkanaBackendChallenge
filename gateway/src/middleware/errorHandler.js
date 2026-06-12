// Normaliza todos los errores hacia el frontend con la forma { error: { message } }.
// Traduce errores del ai-service (axios) y del body parser a status coherentes.
function errorHandler(err, _req, res, _next) {
  // Errores del body parser (express.json)
  if (err.type === "entity.too.large") {
    return res.status(413).json({ error: { message: "Payload demasiado grande" } });
  }
  if (err.type === "entity.parse.failed") {
    return res.status(400).json({ error: { message: "JSON inválido en el body" } });
  }

  // Respuesta de error del ai-service
  if (err.response) {
    const status = err.response.status || 502;
    const detail =
      err.response.data?.detail ||
      err.response.data?.error?.message ||
      "Error en el ai-service";
    return res.status(status).json({ error: { message: detail } });
  }

  // ai-service inalcanzable (no hubo respuesta)
  if (err.request) {
    return res.status(502).json({ error: { message: "ai-service no disponible" } });
  }

  console.error(err);
  return res.status(500).json({ error: { message: "Error interno del servidor" } });
}

module.exports = { errorHandler };
