# Cidade 360 — contratos iniciais da API v1

## Privacidade dos erros de validação

Erros de validação de parâmetros HTTP retornam 422 com lista `detail`,
preservando `loc` (campo), `type` (tipo de falha) e mensagem genérica
`Entrada inválida.`. Não incluem os valores rejeitados (`input`), contexto
(`ctx`) nem texto de exceções. A resposta recebe `Cache-Control: no-store`,
inclusive para rotas de cidades. Erros de combinação entre campos conservam
as mensagens estáticas do contrato. Isso não impede que URLs com dados
pessoais sejam capturadas pelo cliente ou infraestrutura; mantenha logs de
acesso desativados e use somente valores fictícios nos testes.

Os parâmetros de consulta da API v1 são escalares. Repetições de qualquer
nome na mesma consulta, mesmo com valores iguais, retornam 422 com
`{"detail":"Parâmetro de consulta repetido."}` e `Cache-Control: no-store`.
Nomes não declarados para a rota (incluindo filtros de outras rotas ou com
grafia incorreta) retornam 422 com
`{"detail":"Parâmetro de consulta não reconhecido."}` e `Cache-Control: no-store`.
Rotas sem parâmetros de consulta também rejeitam nomes desconhecidos; parâmetros
de caminho não são filtros. A API não escolhe silenciosamente o último valor,
não amplia a consulta descartando filtros e não consulta o catálogo nesses
casos. Nomes e valores recebidos não aparecem nesses erros. Envie apenas
os parâmetros descritos no contrato/OpenAPI da rota, com grafia exata.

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
| GET | `/categories` | Implementado |
| GET | `/places` | Implementado |
| GET | `/places/{placeId}` | Implementado |
| GET | `/products` | Implementado (seleção de observações) |
| GET | `/prices/compare` | Implementado |
| GET | `/places/{placeId}/prices` | Implementado |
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

### Catálogo de categorias e lugares

- `GET /api/v1/categories?limit=50&offset=0` lista categorias ativas,
  com ID, categoria pai, slug, nome e descrição.
- `GET /api/v1/places?city_id=<UUID>&category_id=<UUID>&q=café` busca
  lugares ativos por município obrigatório, categoria exata opcional e
  trecho literal do nome (sem distinção de caixa, preservando acentos).
- Para busca geográfica, envie os três parâmetros conjuntamente:
  `latitude` (-90 a 90), `longitude` (-180 a 180) e `radius_m` (1 a 50.000
  metros). A distância geodésica em metros é calculada por PostGIS;
  o raio não atravessa o filtro do município. Não há cálculo de rota.

Ambas as listas têm limite padrão 50, máximo 100 e deslocamento de 0 a
100.000; a ordenação é nome na colação C e UUID, precedidos pela distância
na busca por raio. Município ou categoria sem correspondência retorna
200 e lista vazia. Entradas inválidas retornam 422; catálogo indisponível
retorna 503 `PLACE_CATALOG_UNAVAILABLE` sem detalhes internos.

O lugar inclui nome, endereço, coordenadas cadastradas, data da última
verificação (quando informada), atualização e fonte ativa com nome, tipo,
atribuição, licença e termos disponíveis. Categorias ou fontes inativas,
lugares pendentes e lugares sem fonte não são retornados. Não significa
que uma fonte tenha sido verificada nem que o estabelecimento esteja aberto.
Nada consulta terceiros ou altera a base. Coordenadas de busca devem ser
fornecidas com consentimento; o aplicativo não as persiste e a resposta
(inclusive 422 e 503) usa no-store. Desative logs de acesso que armazenam URLs
com parâmetros, inclusive de proxy, ao usar geolocalização.

O leitor precisa de SELECT apenas nas colunas listadas na fixture
`infrastructure/database/tests/cities_api_reader.sql`; não dê acesso
a identificadores privados do provedor, descrição interna, metadados privados ou escrita.

### Detalhe e comparação de preços

- `GET /api/v1/places/{placeId}`: os mesmos campos públicos da listagem, com distância nula; UUID inválido 422, lugar ausente/inativo 404 `PLACE_NOT_FOUND`. Fonte/categoria inativa também impede exposição.
- `GET /api/v1/prices/compare?city_id=<UUID>&item_key=cafe&unit=unidade&currency=BRL`: comparação local, por chave normalizada exata, unidade e moeda exatas, sem conversão implícita. Valores monetários decimais são serializados como strings. Retorna fonte, atribuição/licença/termos, observação, validade e status. Somente lugar/categoria/fontes ativos, observações verificadas não futuras e fontes não estimadas.

Escolhe a observação verificada mais recente elegível por lugar (desempate UUID); se sua validade está ausente ou expirada, o lugar é omitido, sem fallback a preço mais antigo. Ordena por valor, nome e UUID antes de paginar (`limit` 1–100, padrão 50; `offset` 0–100000). Catálogo vazio retorna 200 []. Moeda inválida, chave/unidade em branco e paginação inválida retornam 422. Banco indisponível retorna 503 `PRICE_CATALOG_UNAVAILABLE`. Não afirma atualidade do preço ou disponibilidade de estoque; a comparação depende do catálogo local e da validade registrada. Ambos retornam no-store, inclusive erros tratados. O leitor tem apenas SELECT nas colunas necessárias de observações, sem acesso a created_at nem permissão de escrita. Não consulta provedores externos.

### Seleção de produtos observados e histórico

- `GET /api/v1/products?city_id=<UUID>`: lista combinações reais de chave normalizada, moeda e unidade em observações publicadas no catálogo local (não um cadastro mestre de produtos). Nome do item corresponde à observação publicada mais recente daquela combinação, com desempate UUID. Filtros opcionais: `q` busca trecho literal da chave normalizada, sem distinção de caixa; `unit` e `currency` são exatos. Ordem chave, moeda e unidade; não apresenta valores, não garante que exista preço comparável vigente.
- `GET /api/v1/places/{placeId}/prices?item_key=cafe&unit=unidade&currency=BRL`: histórico de uma série, sem misturar moeda/unidade. Ordenação por instante de observação descendente e UUID. `observed_from` (inclusivo) e `observed_before` (exclusivo) opcionais, com fuso horário; início deve ser anterior ao fim. Cada linha contém valor decimal como string, identificação do lugar, moeda/unidade, observação/validade, fonte/atribuição/licença/termos e estado. Status VERIFIED ou STALE e fonte ESTIMATED podem aparecer; não os trate como confirmação de preço atual. Entradas pendentes/rejeitadas, observações futuras e lugares/categorias/fontes inativas não são expostos.

Ambos aceitam limite 1–100 (padrão 50) e offset 0–100000; catálogo vazio ou lugar inexistente/inativo retorna 200 []; filtros inválidos retornam 422; falha de leitura retorna 503 PRICE_CATALOG_UNAVAILABLE. No-store inclusive erros tratados; sem escrita, consulta de provedores ou mudança na política de comparação vigente.

### Proveniência de município

`GET /api/v1/cities/{cityId}/provenance` (migração 0002) retorna
`city_id`, `source_url`, `payload_sha256`, `record_count`,
`retrieved_at` e `imported_at`. Para cidade preexistente sem importação
registrada, os cinco campos de proveniência são nulos; para UUID inexistente,
404; sem acesso à migração ou banco, 503 genérico. A consulta é separada para
preservar o contrato de listagem e detalhe existentes. A data de coleta é uma
declaração do operador e o hash identifica os bytes validados, não prova
criptográfica de origem ou de atualização oficial do cadastro atual.

### Definições mestre (consulta opt-in)

- `GET /api/v1/product-masters?limit=20&offset=0`: máximo 100, lista
  `id, product_key, category_id, name, variant, unit` de definições ativas
  e revisadas, de categoria ativa. Vazio não significa inexistência de
  produtos no mundo real.
- `GET /api/v1/product-masters/{productId}/prices?city_id=<UUID>&currency=BRL`:
  paginação `limit`/ `offset`, moeda ASCII maiúscula obrigatória,
  retorno no mesmo contrato das observações comparáveis anteriores. Filtra
  pelas equivalências ativas revisadas da definição, vinculadas à fonte,
  chave e unidade exatas e ao início de vigência declarado. Não associa
  observações de fontes sem vínculo nem observações anteriores à vigência.
  Uma definição ausente/inativa retorna lista vazia.
- Sem banco ou migração/permissões necessárias: HTTP 503 com
  `PRICE_CATALOG_UNAVAILABLE`. Respostas sem cache. A justificativa privada
  de revisão não é exposta.

Veja [cadastro mestre](../database/PRODUTOS_MESTRE.md). A comparação legada
por chave observada permanece independente e não realiza inferência semântica.

### Proveniência de limite municipal

`GET /api/v1/cities/{cityId}/boundary-provenance` retorna estado UNKNOWN,
LEGACY ou IBGE_SIMPLIFIED, código, URL, versão da API, hash e instantes
quando presentes. Não retorna coordenadas/vértices. 404 para UUID ausente;
503 para banco/migração/permissão indisponível. A malha simplificada é uma
referência cartográfica, não definição legal de divisas.

### Proveniência de lugares importados

`GET /api/v1/places/{placeId}/import-provenance` usa o mesmo filtro público
do detalhe. Retorna ID do lugar, URL e versão de dataset, licença,
atribuição, hash original declarado, hash do pacote normalizado,
coleta e importação. Campos nulos representam origem não importada.
Não retorna ID de origem nem hash de registro. 404 para candidato pendente,
ausente ou não publicado; 503 para banco indisponível.
