const axios = require("axios");
const config = require("../config");

// Proxy al ai-service. El gateway NO conoce la lógica de IA: solo reenvía el contrato REST.
const client = axios.create({ baseURL: config.aiServiceUrl, timeout: 30_000 });

// El user_id sale del JWT (lado servidor), nunca del body del cliente.
async function extract({ content, userId, schemaHint }) {
  const body = { content, user_id: userId };
  if (schemaHint) body.schema_hint = schemaHint;
  const { data } = await client.post("/extract", body);
  return data;
}

async function chat({ documentId, question, userId }) {
  const { data } = await client.post("/chat", {
    document_id: documentId,
    question,
    user_id: userId,
  });
  return data;
}

module.exports = { extract, chat };
