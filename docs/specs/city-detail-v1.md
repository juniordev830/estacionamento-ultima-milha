# Consulta de cidade por ID

`GET /api/v1/cities/{cityId}` consulta um UUID pela chave primária, com
parâmetro vinculado na consulta e a mesma projeção `CitySummary` da lista.
Não retorna coordenadas, endereços ou dados pessoais.

- ID cadastrado: 200 com `CitySummary`. ID válido sem correspondência: 404
  com código `CITY_NOT_FOUND`. ID malformado: 422 pela validação do FastAPI,
  sem consultar o banco.
- DSN ausente, falha de conexão ou consulta: mesmo 503 genérico da lista.
- Reusa a conta de leitura, os timeouts e a transação somente leitura.
  Não altera schema, permissões, catálogo, metadados nem liveness.
- A suíte PostGIS descartável verifica os catálogos vazio e preenchido com
  fixtures inventadas, sem usar serviços externos.
