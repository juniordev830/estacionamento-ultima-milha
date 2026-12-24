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
- Cada observação de preço mantém `observed_at`, `source_id` e `verification_status`. O tipo de origem é obtido do cadastro da fonte (`data_sources`), evitando que o cliente declare uma origem diferente da fonte associada.
- Não atualizar o valor antigo de preço: inserir nova observação preserva histórico.
- Horários e dados variáveis não serão considerados atuais sem política de atualização por categoria.

## Aplicação

A migração `infrastructure/database/migrations/0001_initial_schema.sql` requer PostgreSQL com extensão PostGIS disponível. Ela deve ser executada em banco de desenvolvimento descartável antes de qualquer ambiente compartilhado. Não executar automaticamente em produção.

### Verificação da migração

O job `Cidade 360 PostGIS migration` no GitHub Actions aplica a migração em um banco descartável e vazio, criado a partir de `template0`. O teste verifica as seis tabelas, os índices espaciais GiST e uma consulta de distância com dados fictícios, revertidos ao final. A verificação não usa segredos de produção nem conecta a API ao banco.

### Migração 0002: proveniência municipal

A tabela `ibge_municipal_imports` registra hash exato SHA-256 do snapshot,
quantidade, URL oficial, instante declarado de coleta e instante de importação
do banco. A coluna opcional `cities.ibge_import_id` identifica a importação
original de cada cidade nova; cidades antigas não são alteradas. O campo
`timezone` passa a aceitar NULL quando desconhecido; o
default histórico de cadastro manual não foi alterado. O importador explicita
NULL, e não infere limites municipais. Consulte o [guia](IMPORTACAO_IBGE.md).

### Migração 0003: registro de fontes e revisão independente

Acrescenta `registry_key` única opcional para fontes submetidas pela nova
CLI, `reviewed_at` e `review_basis`. As fontes novas passam a usar
`is_active=false` por default; fontes existentes são preservadas integralmente.
Uma fonte com chave de registro só pode ficar ativa se tiver revisão e
justificativa preenchidas. A justificativa administrativa não integra a
projeção pública. A taxonomia piloto usa a hierarquia já existente de
categorias. Veja
[provisionamento](PROVISIONAMENTO_CATALOGO.md).

### Migração 0004: produto mestre

Definições de produto e vínculos fonte/chave/unidade têm aprovação separada.
A FK composta evita divergência de unidade entre vínculo e mestre. A chave
neutra é única; cada trio fonte/chave/unidade é único, sem remapeamento
automático. Observações legadas permanecem inalteradas. Consulte
[produto mestre](PRODUTOS_MESTRE.md).

### Migração 0005: limite municipal simplificado

A tabela `municipal_boundaries` armazena uma geometria MultiPolygon
SRID 4326 por código e UUID municipal consistentes, com fonte, versão,
SHA-256, coleta e importação. Limites manuais continuam prioritários;
não existem sobrescrita automática nem inferência de geometria ausente.
Veja [limites municipais](LIMITES_IBGE.md).

### Migração 0006: proveniência de instituições públicas

`public_place_imports` registra proveniência de primeira importação por
lugar, garantindo associação à identidade fonte/ID original, licença,
atribuição, versão, hashes e instantes. Não altera lugares anteriores,
não publica candidatos e não expõe identificadores do provedor no HTTP.
Veja [importação de lugares públicos](IMPORTACAO_LUGARES_PUBLICOS.md).
