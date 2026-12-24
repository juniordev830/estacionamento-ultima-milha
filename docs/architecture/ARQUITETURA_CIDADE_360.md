# Cidade 360 — arquitetura de referência

**Status:** arquitetura inicial aprovada para implementação incremental  
**Decisão principal:** monólito modular, API-first e banco geográfico compartilhado.

## 1. Contexto

O repositório começou como uma ferramenta Python de linha de comando para comparar estacionamentos e gerar rotas. A evolução para Cidade 360 deve preservar esse comportamento enquanto introduz domínios de cidades, lugares, categorias, preços e planejamento.

## 2. Visão lógica prevista (alvo, não implementação integral)

```mermaid
flowchart TD
    WEB[Aplicação Web React] --> API[API FastAPI]
    ANDROID[Aplicativo Android React Native] --> API
    IOS[Aplicativo iOS React Native] --> API
    API --> DOM[Domínios modulares]
    DOM --> DB[(PostgreSQL + PostGIS)]
    DOM --> CACHE[(Redis - quando necessário)]
    DOM --> PROVIDERS[Adaptadores de provedores externos]
    PROVIDERS --> MAPS[Mapas, geocodificação e rotas]
    PROVIDERS --> DATA[Fontes públicas e comerciais]
```

## 3. Decisões arquiteturais

### ADR-001 — Monólito modular primeiro

**Decisão:** manter uma aplicação backend implantável, separada internamente por domínios. Não iniciar com microsserviços.

**Motivo:** reduz custo operacional e complexidade de transações, testes e implantação durante a validação do produto. Extração de serviços só será considerada quando métricas de escala, isolamento ou autonomia justificarem.

### ADR-002 — API-first e contrato versionado

**Decisão:** expor API REST sob `/api/v1`, com schemas de entrada e saída, paginação e erros padronizados.

**Motivo:** web e mobile dependem do mesmo contrato; alterações devem ser aditivas sempre que possível.

### ADR-003 — PostgreSQL + PostGIS

**Decisão:** usar PostgreSQL como fonte transacional e PostGIS para geometria, pontos e consultas espaciais.

**Motivo:** evita banco por cidade e permite consultas por proximidade, limites municipais e regiões.

### ADR-004 — Proveniência como dado de primeira classe

**Decisão:** registrar fonte, instante de observação e estado de verificação para dados externos e preços.

**Motivo:** preços, horários e disponibilidade variam e não podem ser exibidos sem contexto de origem e atualização.

### ADR-005 — Adaptadores para provedores

**Decisão:** isolar Google Maps, OpenStreetMap e outras fontes em adaptadores internos. Nenhum módulo de domínio deve depender diretamente de SDK específico.

**Motivo:** permite trocar ou combinar provedores e respeitar licenças, quotas, atribuição e condições de armazenamento.

### ADR-006 — Clientes móveis compartilhando contratos

**Decisão:** React Native com Expo para Android e iOS; React + TypeScript para web; compartilhar contratos, cliente HTTP e tokens de design quando tecnicamente adequado.

**Motivo:** reduzir duplicação sem forçar componentes específicos de cada plataforma a serem compartilhados.

## 4. Limites dos módulos

- `cities`: municípios, UFs, bairros e limites territoriais.
- `categories`: taxonomia de lugares, produtos e serviços.
- `places`: estabelecimentos e pontos de interesse.
- `catalog`: produtos, serviços e unidades.
- `pricing`: observações, histórico e comparação de preços.
- `mobility`: estacionamento, transporte e rotas.
- `tourism`: atrações, eventos e hospedagem.
- `planning`: viagens, favoritos, roteiros e orçamentos.
- `identity`: contas, autenticação e autorização.
- `sources`: fontes, conectores e proveniência.
- `moderation`: denúncias, validação e auditoria.

Os módulos comunicam-se por serviços e contratos explícitos. Evitar importações de modelos internos de um domínio por outro.

## 5. Padrões da API

- Prefixo: `/api/v1`.
- Recursos no plural e nomes consistentes em `snake_case` no banco e `camelCase` no JSON.
- Paginação em todas as listagens.
- Filtros por query string.
- `POST` para criação; `PATCH` para atualização parcial.
- Respostas de erro: `{ "error": { "code": "...", "message": "...", "details": {} } }`.
- Códigos: 400, 401, 403, 404, 409, 422 e 500 conforme semântica.
- Validar entradas e respostas de provedores externos na fronteira.
- Documentação OpenAPI versionada junto ao código.

## 6. Segurança e privacidade

- Não exigir localização precisa para pesquisa por cidade/endereço.
- Solicitar consentimento antes de acessar GPS.
- Não reter coordenadas precisas sem finalidade definida.
- Segredos fora do repositório.
- Permissões mínimas em CI e runtime.
- Rate limiting e proteção contra abuso antes da abertura pública.
- Auditoria para alterações de preço e perfil empresarial.
- Política de retenção por tipo de dado e revisão jurídica LGPD antes do lançamento.

## 7. Estratégia de evolução

1. Documentação, contratos e API de saúde.
2. Schemas de domínio e migração inicial do banco.
3. Repositórios e casos de uso de cidades/lugares.
4. Pesquisa geográfica e adaptadores de mapas.
5. Preços e proveniência.
6. Web responsiva.
7. Mobile.
8. Planejamento, recomendação e expansão de cobertura.

## 8. Estrutura de código prevista

```text
apps/
  api/
    src/cidade360/
      core/
      modules/
      main.py
    tests/
  web/
  mobile/
packages/
  api-client/
  contracts/
  design-tokens/
infrastructure/
  database/migrations/
  docker/
```

A estrutura será introduzida gradualmente; não mover todos os arquivos legados em uma única alteração.

## Implementação incremental: catálogo web local

A fatia atual usa ativos HTML/CSS e JavaScript explícitos em
`apps/api/src/cidade360/web/`, servidos pela própria FastAPI via
`web_catalog.py`. Consulta somente a API v1 na mesma origem, com credencial
leitora mantida no servidor. Não adiciona npm/runtime frontend ou CDN; React,
React Native e o compartilhamento de componentes da ADR-006 seguem como
evolução possível quando as necessidades justificarem a migração. A etapa web
responsiva local cobre cidades, lugares, detalhe, filtro espacial manual e
preços observados. Não há login, integração externa ou publicação. O
[guia](CATALOGO_WEB_LOCAL.md) identifica limites e testes.
