# Cidade 360

**Inteligência urbana. Tudo sobre sua cidade.**

O Cidade 360 é a evolução do projeto Estacionamento Última Milha para uma plataforma de descoberta e comparação de informações urbanas. O objetivo é ajudar moradores, turistas e viajantes a encontrar lugares, serviços, comércio, turismo, mobilidade e preços com origem e data de atualização identificadas.

> O produto está em fase inicial de fundação. A cobertura de dados e as funcionalidades serão entregues gradualmente; informações ainda não integradas não são simuladas como dados reais.

## Mapa da arquitetura

<!-- mapa-arquitetura: referencia-2026-12-17 -->

O [comparador legado](app.py) e a [API Cidade 360](apps/api/src/cidade360/main.py) funcionam em separado. O catálogo consulta um PostgreSQL/PostGIS já migrado; a API não aplica migrações e o CLI não depende desse banco.

```mermaid
flowchart TD
  subgraph MAPA["Fluxo do projeto"]
    Input("Arquivo local<br/>exemplo.json")
    CLI("Comparador de estacionamentos<br/>app.py")
    Out("Relatório do comparador<br/>JSON ou CSV")
    HTTP("Cliente HTTP<br/>API v1")
    API("API e readiness<br/>apps/api/src/cidade360/main.py")
    Repo("Consultas de cidades<br/>modules/cities/repository.py")
    DB("PostgreSQL e PostGIS<br/>public.cities")
    Input -->|"alimenta"| CLI
    CLI -->|"compara e emite"| Out
    HTTP -->|"consulta"| API
    API -->|"valida e delega a"| Repo
    Repo -->|"lê dados de"| DB
  end
  classDef card fill:#f1f3ff,stroke:#8b80ad,color:#222440
  classDef output fill:#e6f4ea,stroke:#82a993,color:#20362b
  class Input,CLI,Out,HTTP,API,Repo card
  class DB output
  style MAPA fill:#e4e8fb,stroke:#9b8cba,color:#232642
  linkStyle default stroke:#51466e,stroke-width:2px
```

## Escopo do produto

- Exploração de municípios, bairros e regiões.
- Pesquisa geográfica de estabelecimentos e pontos de interesse.
- Categorias de comércio, alimentação, turismo, saúde e serviços.
- Comparação de preços com fonte, unidade, moeda e data de observação.
- Mobilidade, rotas e reaproveitamento do comparador de estacionamentos.
- Planejamento de viagens e orçamento em fases posteriores.

## Estado atual

- O comparador original de estacionamentos permanece disponível no CLI (`app.py`).
- A fundação da API FastAPI está em `apps/api/`: saúde, prontidão, metadados, catálogo municipal e detalhe, com filtros de nome, UF e código IBGE.
- O catálogo requer dados provisionados em PostgreSQL/PostGIS; não há integração com fontes reais nesta versão.
- Pesquisa de lugares, preços, categorias e interface web permanecem pendências do MVP descrito nos requisitos.
- Os schemas iniciais de cidades, lugares e observações de preço estão em `apps/api/src/cidade360/modules/`.
- O esquema geográfico inicial está em `infrastructure/database/migrations/0001_initial_schema.sql`.
- A migração do CLI será gradual; nenhum comportamento legado deve ser removido sem testes de caracterização.

## Executar o comparador legado

Requer Python 3.10 ou superior.

```bash
python app.py exemplo.json
python -m unittest discover -v
```

Antes de gerar o relatório, o programa rejeita caracteres Unicode incompletos
nos nomes e endereços usados na saída. Acentos e emojis válidos são preservados.

Exportação CSV:

```bash
python app.py exemplo.json --csv > relatorio.csv
```

## Executar a API em desenvolvimento

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements-dev.txt
# PowerShell:
$env:PYTHONPATH = "apps/api/src"
python -m uvicorn cidade360.main:app --reload

# Linux/macOS:
PYTHONPATH=apps/api/src python -m uvicorn cidade360.main:app --reload
```

- Health: `http://127.0.0.1:8000/api/v1/health`
- Readiness: `http://127.0.0.1:8000/api/v1/ready` (consulta limitada de leitura ao catálogo)
- Metadados: `http://127.0.0.1:8000/api/v1/meta`
- Catálogo: `http://127.0.0.1:8000/api/v1/cities`; detalhe de um UUID: `/api/v1/cities/{cityId}`.
- Swagger: `http://127.0.0.1:8000/api/v1/docs`
- OpenAPI: `http://127.0.0.1:8000/api/v1/openapi.json`

O catálogo requer um PostgreSQL/PostGIS já migrado e o DSN explícito em
`CIDADE360_DATABASE_DSN` (variável de ambiente, nunca versione o valor).
Use uma conta com leitura apenas nas colunas públicas de `public.cities`.
Para consultar uma página, use `/api/v1/cities?limit=20&offset=0`. O array
continua com os mesmos campos e, sem esses parâmetros, a lista continua
completa. Para buscar pelo nome e filtrar por UF, use
`/api/v1/cities?q=Natal&state_code=RN&limit=20`. O termo busca um trecho literal
do nome, ignora maiúsculas e minúsculas, mas distingue acentos.
Para encontrar um município pelo código IBGE presente no catálogo, use
`/api/v1/cities?ibge_code=9900004` (código fictício da suíte de integração).
O filtro compara exatamente sete dígitos ASCII, preserva zeros iniciais
e pode ser combinado com nome, UF e paginação.
Limites e consistência entre chamadas estão no
[contrato da API](docs/api/CONTRATOS_API_V1.md).

Sem conexão, o catálogo retorna HTTP 503 e o health continua reportando
somente a atividade do processo. O readiness retorna 200 se o catálogo puder
ser lido (mesmo vazio) ou 503 se não estiver disponível, sem retornar dados
de cidades ou detalhes da conexão. A API não aplica migrações nem semeia dados.

## Testes

```bash
python -m unittest discover -v
PYTHONPATH=apps/api/src python -m unittest discover -s apps/api/tests -v
```

## Documentação

- [Requisitos do produto](docs/product/REQUISITOS_CIDADE_360.md)
- [Arquitetura](docs/architecture/ARQUITETURA_CIDADE_360.md)
- [Contratos da API](docs/api/CONTRATOS_API_V1.md)
- [Modelo de dados](docs/database/MODELO_DADOS_INICIAL.md)
- [Migração do estacionamento](docs/migration/MIGRACAO_ESTACIONAMENTO.md)
- [Segurança e dados](docs/security/SEGURANCA_E_DADOS.md)
- [Privacidade do comparador legado](docs/PRIVACIDADE_LOCALIZACAO.md)

## Fontes de dados

Integrações com mapas, dados públicos e fontes comerciais deverão respeitar licenças, atribuição, quotas e condições de armazenamento. Preços e disponibilidade somente serão apresentados como confirmados quando houver fonte e atualização adequadas.

## Diretrizes de contribuição

- Desenvolver em branches separadas.
- Abrir pull request para `main`.
- Manter testes antigos e novos aprovados.
- Atualizar contratos e documentação junto das alterações.
- Não versionar segredos, arquivos `.env` ou dados pessoais.

Mantido por [João Junior](https://github.com/juniordev830).
