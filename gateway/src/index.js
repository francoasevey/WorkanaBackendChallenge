require("dotenv").config();
const express = require("express");
const cors = require("cors");
const config = require("./config");
const apiRouter = require("./routes");
const { errorHandler } = require("./middleware/errorHandler");

const app = express();
// CORS para que el frontend (otro origen, ej. localhost:5173) consuma la API. Auth por
// header Authorization (no cookies), así que un origin abierto/configurable es seguro.
app.use(cors({ origin: process.env.CORS_ORIGIN || "*" }));
app.use(express.json({ limit: "2mb" }));

app.get("/health", (_req, res) => {
  res.json({ status: "ok", service: "gateway" });
});

app.use("/api", apiRouter);

// Error handler normalizado (debe ir último).
app.use(errorHandler);

app.listen(config.port, () => {
  console.log(`Gateway listening on port ${config.port}`);
});

module.exports = app;
