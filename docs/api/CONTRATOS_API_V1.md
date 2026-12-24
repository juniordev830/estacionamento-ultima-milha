# Cidade 360 — contratos iniciais da API v1

## Base URL

`/api/v1`

A aplicação FastAPI inicial publica OpenAPI em `/api/v1/openapi.json`, Swagger UI em `/api/v1/docs` e ReDoc em `/api/v1/redoc`.

## Endpoints iniciais já implementados

### `GET /api/v1/health`

Verifica se o processo HTTP está ativo. Não afirma que banco, cache ou provedores externos estão disponíveis.

Resposta `200`:

```json
{
  "status": "ok",
  "service": "cidade-360-api"
}
```

### `GET /api/v1/ready`

Verifica a consulta de leitura ao catálogo (até um registro; vazio é válido).
HTTP 200: `{"status":"ready","service":"cidade-360-api"}`. Ausência de DSN
ou falha de banco: HTTP 503 com o mesmo objeto `CITY_CATALOG_UNAVAILABLE`
do catálogo, sem detalhes da conexão. Não altera dados. A rota health
continua verificando somente o processo HTTP.

### `GET /api/v1/meta`

Retorna identificação do produto e versões.

Resposta `200`:

```json
{
  "product": "Cidade 360",
  "version": "0.1.0",
  "api_version": "v1"
}
```

### `GET /api/v1/cities`

Retorna um array de `CitySummary`: `id`, `name`, `state_code`, `country_code`
e `ibge_code` (opcional, serializado como `null` quando ausente). A lista é
ordenada por UF e nome na colação C, com UUID para desempate. Um catálogo
vazio retorna `200 []`. Nenhum endereço, coordenada ou dado pessoal é retornado.

Se a dependência de leitura não estiver configurada ou acessível, retorna HTTP 503
com `error.code = CITY_CATALOG_UNAVAILABLE` e uma mensagem genérica. A
verificação de atividade em `/health` não depende do banco.

A paginação é opcional: `limit` aceita 1 a 100, e `offset` aceita 0 a
100.000 (padrão zero). Informar apenas `offset` usa limite 50. Sem os dois,
o endpoint ainda retorna a lista completa. Um valor inválido retorna 422;
uma página que passa do fim retorna `200 []`. O formato continua um array,
sem total ou cursor. Cada página usa uma única consulta ordenada, mas
inserções ou alterações entre chamadas podem deslocar itens: não há snapshot
entre páginas. Esta rota não filtra nem consulta fontes externas.

### `GET /api/v1/cities/{cityId}`

Consulta um UUID obtido do catálogo e retorna o mesmo `CitySummary` da lista.
Quando o UUID é válido, mas não está no catálogo, retorna HTTP 404 com
`error.code = CITY_NOT_FOUND`. Um valor incompatível com UUID retorna 422
pela validação do FastAPI, sem consultar o banco. A indisponibilidade do
catálogo retorna o mesmo HTTP 503 genérico da listagem.

## Recursos planejados

| Método | Recurso | Estado |
|---|---|---|
| GET | `/categories` | Planejado |
| GET | `/places` | Planejado |
| GET | `/places/{placeId}` | Planejado |
| GET | `/products` | Planejado |
| GET | `/prices/compare` | Planejado |
| POST | `/routes/estimate` | Planejado |
| POST | `/trips` | Planejado |
| GET | `/trips/{tripId}` | Planejado |
| POST | `/reports` | Planejado |

## Regras de contrato

- Listagens deverão aceitar paginação (`page`, `pageSize`) e filtros documentados.
- `pageSize` terá limite máximo definido para evitar consultas excessivas.
- Identificadores serão UUIDs nos recursos internos.
- Campos de entrada e saída serão schemas distintos.
- Erros de validação serão padronizados antes de liberar os endpoints de domínio.
- Datas serão ISO 8601 com fuso horário explícito.
- Valores monetários serão decimais, acompanhados de moeda e unidade.
- O cliente não poderá definir `verification_status`; o estado de verificação será controlado pelo servidor.
- O tipo de origem será derivado do registro `data_sources` associado, não aceito como declaração livre do cliente.
- Coordenadas usarão latitude e longitude WGS84; a persistência usará tipos PostGIS.
- Respostas de provedores externos serão tratadas como dados não confiáveis.

## Envelope de erro planejado

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Os dados enviados são inválidos.",
    "details": {}
  }
}
```

## Compatibilidade

A API será aditiva sempre que possível. Alterações incompatíveis exigem nova versão ou período de depreciação documentado. O contrato OpenAPI será gerado e testado junto à implementação.

### Filtro de UF no catálogo

Use `GET /api/v1/cities?state_code=RN&limit=20&offset=0`. A UF aceita
maiúsculas ou minúsculas, sem espaços; enviar valor em branco, `null` ou
uma sigla desconhecida retorna HTTP 422. O filtro é aplicado antes da ordenação
e da página. Sem paginação, apenas a UF é restringida; sem UF, o catálogo
continua completo ou paginado conforme os parâmetros anteriores.

### Busca por nome do município

Use `GET /api/v1/cities?q=Natal&state_code=RN&limit=20`. O parâmetro opcional
`q` aceita até 100 caracteres, elimina espaços nas extremidades e procura um
trecho literal do nome, sem distinção de caixa e sem remover acentos. A busca
é aplicada antes da ordenação e da paginação e pode ser combinada com a UF.
Um termo vazio ou inválido retorna HTTP 422; sem correspondências, HTTP 200 e
um array vazio. O formato de resposta continua o mesmo.

### Filtro por código IBGE

Use `GET /api/v1/cities?ibge_code=9900004` (exemplo fictício).
O valor deve conter exatamente sete dígitos ASCII e é comparado como texto,
sem remoção de zeros iniciais. Ausência de correspondência retorna HTTP 200
com array vazio; códigos nulos no catálogo não correspondem. Valor inválido
retorna HTTP 422 antes da consulta. O filtro é combinado por interseção com
nome e UF, antes da ordenação e da página. A API não verifica se o código foi
atribuído pelo IBGE: a consulta usa exclusivamente o catálogo local.
