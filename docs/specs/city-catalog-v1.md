# Primeira consulta do catálogo Cidade 360

`GET /api/v1/cities` lê somente as colunas de `CitySummary` no catálogo
PostgreSQL/PostGIS: id, nome, UF, país e código IBGE opcional. Não consulta
endereços, coordenadas, pessoas ou serviços externos.

- HTTP 200 com um array ordenado por UF e nome em colação C, depois por UUID.
  Sem registros, a resposta é `[]`. Não há paginação nesta primeira fatia.
- A conexão usa o DSN explícito `CIDADE360_DATABASE_DSN`, modo de transação
  somente leitura e limites de 3 s para conexão e instrução. Use um usuário
  que só pode ler as colunas necessárias de `public.cities`.
- Sem configuração ou se o catálogo não puder ser consultado, HTTP 503 com
  um código e uma mensagem estáveis, sem detalhes de credencial ou do driver.
  `/health` continua independente e `/meta` não muda.
- Os testes só usam catálogo descartável, em localhost, com dados inventados.
  O teste PostGIS separado deve falhar se faltar configuração ou conexão.
