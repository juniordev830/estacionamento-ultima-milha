# Cidade 360 — modelo de dados inicial

## Objetivo

Definir a primeira estrutura relacional para municípios, regiões, categorias, lugares, fontes e observações de preço. O esquema é inicial e deverá evoluir por migrações versionadas.

## Entidades e relacionamentos

```mermaid
erDiagram
    CITIES ||--o{ NEIGHBORHOODS : contains
    CITIES ||--o{ PLACES : contains
    CATEGORIES ||--o{ CATEGORIES : parent_of
    CATEGORIES ||--o{ PLACES : classifies
    DATA_SOURCES ||--o{ PLACES : supplies
    DATA_SOURCES ||--o{ PRICE_OBSERVATIONS : records
    PLACES ||--o{ PRICE_OBSERVATIONS : has
```

## Tabelas da migração 0001

- `cities`: município, UF, código IBGE, fuso horário e limite geográfico opcional.
- `neighborhoods`: bairros vinculados ao município.
- `categories`: categorias hierárquicas.
- `data_sources`: origem, tipo, atribuição e referência de licença/termos.
- `places`: estabelecimento ou ponto de interesse com ponto geográfico.
- `price_observations`: histórico imutável de observações de preço, com unidade, moeda, fonte e status.

## Regras importantes

- Código IBGE, quando informado, deve ter sete dígitos e ser único.
- UF deve ser uma das unidades federativas brasileiras.
- Coordenadas serão armazenadas como `geography(Point, 4326)` para busca por distância em metros.
- Limites municipais e de bairros serão `geometry(MultiPolygon, 4326)`.
- Índices GiST serão criados nas colunas espaciais.
- Valores de preço serão `numeric(12,2)`, nunca `float`.
- Cada observação de preço mantém `observed_at`, `source_id`, `source_type` e `verification_status`.
- Não atualizar o valor antigo de preço: inserir nova observação preserva histórico.
- Horários e dados variáveis não serão considerados atuais sem política de atualização por categoria.

## Aplicação

A migração `infrastructure/database/migrations/0001_initial_schema.sql` requer PostgreSQL com extensão PostGIS disponível. Ela deve ser executada em banco de desenvolvimento descartável antes de qualquer ambiente compartilhado. Não executar automaticamente em produção.
