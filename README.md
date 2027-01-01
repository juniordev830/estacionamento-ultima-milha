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
    Input("JSON regular com conferência de identidade até 1 MB ou stdin<br/>exemplo.json")
    CLI("Valida todas as opções e controles de texto<br/>depois filtra e ordena · app.py")
    Out("Relatório do comparador<br/>JSON, CSV, resumo agregado<br/>alternativas eficientes ou diagnóstico")
    WEB("Catálogo web responsivo<br/>modo legado ou mestre · paginação e nova tentativa · foco nos resultados · HTML/CSS/JS")
    HTTP("Cliente HTTP<br/>API v1")
    API("API, filtros escalares declarados e readiness<br/>apps/api/src/cidade360/main.py")
    Repo("Consultas de cidades<br/>modules/cities/repository.py")
    Places("Consultas de categorias e lugares<br/>modules/places/repository.py")
    Prices("Seleção, histórico e comparação de preços<br/>modules/pricing/repository.py")
    Submit("Operador local<br/>cidade360.register_place")
    SubmitPrice("Operador local de preços<br/>cidade360.register_price")
    Preview("Relatório de validação JSON<br/>sem contato com o banco")
    IBGE("Importador local de municípios<br/>cidade360.import_ibge")
    Taxonomy("Operadores locais<br/>cidade360.provision_catalog")
    PublicPlaces("Importador de instituições públicas<br/>cidade360.import_public_places")
    Boundary("Importador local de limites<br/>cidade360.import_boundary")
    Annual("Validador local MMD RN 2023<br/>cidade360.validate_annual_boundary")
    AnnualReport("Relatório e arquivo anual separado<br/>opcional, sem geofence")
    Master("Operador local de produtos<br/>cidade360.provision_products")
    DB("PostgreSQL e PostGIS<br/>cidades, lugares, fontes, produtos e observações")
    Input -->|"alimenta"| CLI
    CLI -->|"compara e emite"| Out
    WEB -->|"GET mesma origem"| API
    HTTP -->|"consulta"| API
    API -->|"valida e delega a"| Repo
    Repo -->|"lê dados de"| DB
    API -->|"valida e delega a"| Places
    Places -->|"filtra e mede distância"| DB
    Submit -->|"--validate"| Preview
    Submit -->|"--apply ou modo legado: insere candidato pendente"| DB
    SubmitPrice -->|"--validate"| Preview
    SubmitPrice -->|"--apply ou modo legado: insere pendente"| DB
    IBGE -->|"insere códigos novos + proveniência"| DB
    Taxonomy -->|"taxonomia piloto e fontes inativas"| DB
    PublicPlaces -->|"insere pendentes com licença e proveniência"| DB
    Boundary -->|"insere limite simplificado com proveniência"| DB
    Annual -->|"confere ZIP e recorte via GDAL"| AnnualReport
    AnnualReport -->|"apply explícito, edição histórica"| DB
    Master -->|"insere definições e equivalências pendentes"| DB
    API -->|"valida e delega a"| Prices
    Prices -->|"compara moeda, unidade e equivalência revisada quando solicitada"| DB
  end
  classDef card fill:#f1f3ff,stroke:#8b80ad,color:#222440
  classDef output fill:#e6f4ea,stroke:#82a993,color:#20362b
  class Input,CLI,Out,WEB,HTTP,API,Repo,Places,Prices,Submit,SubmitPrice,IBGE,Taxonomy,Master,Boundary,PublicPlaces,Annual card
  class DB,AnnualReport,Preview output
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
- O catálogo requer dados provisionados em PostgreSQL/PostGIS. A CLI de importação municipal aceita snapshots oficiais IBGE Localidades conferidos pelo operador, sem consultar a rede automaticamente; não há conectores automáticos ou fornecimento de lugares/preços reais.
- Listagem de categorias, busca municipal de lugares com fonte, texto e raio PostGIS, detalhe público do lugar e comparação de observações de preço disponíveis. Seleção de produtos observados e histórico de preços também disponíveis. Cadastro administrativo local de candidatos a lugares, mediante revisão independente; validação prévia do JSON com `--validate` sem conexão ao banco. Submissão administrativa local de observações monetárias pendentes, mediante revisão independente. Interface web responsiva local de cidades, lugares, filtros geográficos manuais e preço observado. Taxonomia piloto própria de 21 categorias e submissão explícita de fontes inativas até revisão independente. Cadastro mestre local de produtos/serviços e equivalências explícitas por fonte mediante revisão independente. Provisionamento de lugares/preços reais com direitos confirmados, fluxo completo de moderação e clientes móveis permanecem pendências.
- Os schemas iniciais de cidades, lugares e observações de preço estão em `apps/api/src/cidade360/modules/`.
- O esquema geográfico inicial está em `infrastructure/database/migrations/0001_initial_schema.sql`; a migração 0002 registra proveniência municipal e permite fuso desconhecido nos novos municípios importados. A migração 0003 acrescenta chave e revisão cadastral de fontes e torna novas fontes inativas por padrão, preservando registros anteriores. A migração 0004 adiciona definições mestre e equivalências por fonte. A migração 0005 conserva snapshots municipais simplificados separados dos limites legados. A migração 0006 acrescenta a proveniência de lugares públicos importados. A migração 0007 acrescenta a edição histórica anual separada do limite ativo. Aplique as sete em sequência no banco local, sem modificar registros existentes.
- A migração do CLI será gradual; nenhum comportamento legado deve ser removido sem testes de caracterização.

## Executar o comparador legado

Requer Python 3.10 ou superior.

```bash
python app.py exemplo.json
python -m unittest discover -v
```

O comparador aceita arquivo JSON regular de até 1 MB ou entrada padrão indicada por `-`. Rejeita links simbólicos finais e arquivos especiais, incluindo FIFO, sem exibir o caminho nos erros de abertura. Em POSIX, quando o sistema oferece as flags necessárias, evita seguir um link ou bloquear em uma FIFO trocada durante a abertura. Confere identidade, tamanho e datas observáveis do arquivo antes e após a leitura; rejeita mudanças detectadas sem emitir relatório. Não é uma captura transacional: use diretórios confiáveis e evite edição simultânea; isso não isola caminhos pais controlados por terceiros. Chaves JSON duplicadas são rejeitadas sem reproduzir seu conteúdo.

Antes de aplicar os filtros de preço, caminhada e tempo total, o comparador
valida os nomes, endereços, valores e duração total de **todas** as opções.
Uma opção excluída por um limite não pode esconder dados inválidos; nesse caso,
a CLI encerra com código 2, sem emitir relatório parcial em JSON ou CSV.
Acentos e emojis válidos são preservados; caracteres Unicode incompletos e
controles C0/C1 (incluindo tabulação, quebras de linha, escape terminal e DEL)
são rejeitados antes dos filtros e sem reproduzir o texto de entrada no erro. A serialização completa ocorre antes da saída: se o relatório não
puder ser convertido (por exemplo, soma inteira acima do limite decimal do
Python), a CLI retorna código 2 sem relatório parcial. Falhas de escrita no
destino da saída não constituem uma gravação transacional. Os links são gerados apenas para opções que passam pelos filtros,
sem realizar consultas de rede.

Exportação CSV (prefixos de fórmula são neutralizados mesmo quando precedidos
por espaços ou BOM; isso não garante segurança em todos os importadores):

```bash
python app.py exemplo.json --csv > relatorio.csv
```

Resumo JSON para compartilhamento com menos detalhes identificáveis:

```bash
python app.py exemplo.json --resumo
```

O resumo mantém os mesmos limites e validações do relatório detalhado, mas
retorna somente quantidades de opções aceitas e rejeitadas e os valores
mínimos/máximos de custo (reais) e tempo total (minutos) das aceitas. Sem
opções aceitas, esses valores são `null`. Não exibe nomes, endereços ou links
de rota; não pode ser combinado com `--csv`. Agregados de grupos pequenos
ainda podem revelar informações por inferência; confira antes de compartilhar.

### Diagnóstico dos limites (CLI)

```bash
python app.py exemplo.json --diagnostico-limites
```

O diagnóstico explica por que as alternativas fornecidas não passaram pelos
limites, sem mostrar nomes, endereços, links, valores individuais ou os
próprios valores dos limites. A validação e os critérios são os mesmos
do comparador detalhado: igualdade com o limite é aceita.

- `por_criterio`: número de opções acima de cada limite (uma opção pode
  contribuir para mais de um contador).
- `combinacoes_exclusivas`: sete combinações possíveis de critérios
  excedidos, incluindo zeros; cada opção excluída aparece em exatamente uma
  combinação. A soma coincide com `fora_do_limite`.
- `limite_total_configurado`: indica se o limite combinado de direção e
  caminhada foi informado; quando ausente, o contador de tempo total é zero.

A entrada é validada integralmente e não é modificada. O modo é incompatível
com `--csv`, `--resumo` e `--eficientes`. O relatório usa apenas estimativas
fornecidas pelo usuário, sem consulta à rede; não mede disponibilidade real,
segurança ou acessibilidade. Contagens agregadas não garantem anonimato.

### Alternativas eficientes (CLI)

```bash
python app.py exemplo.json --eficientes
```

Após validar a entrada completa e aplicar os mesmos limites, o comparador
retorna apenas as alternativas não dominadas: uma alternativa é descartada
quando outra custa no máximo o mesmo, tem tempo total e caminhada no máximo
iguais e é estritamente melhor em pelo menos uma das três medidas. Empates
exatos são mantidos, assim como trocas legítimas entre preço, tempo e caminhada.
O resultado mantém a ordenação solicitada, inclui `minutos_caminhada` para
comparar as opções e distingue `dentro_do_limite` (todas as aceitas),
`eficientes` (quantas foram exibidas) e `opcoes_dominadas` (quantas foram
omitidas). O modo não pode ser combinado com `--csv` ou `--resumo`.

A comparação tem custo quadrático, limitado às 100 opções de entrada. Não
estima dados de trânsito nem verifica disponibilidade, segurança, qualidade ou
acessibilidade física: depende dos valores fornecidos. Como o JSON detalhado,
inclui nomes e links de rota; use `--resumo` quando quiser reduzir exposição.
Nenhum link é aberto automaticamente.

## Executar a API em desenvolvimento

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements-dev.txt
# PowerShell:
$env:PYTHONPATH = "apps/api/src"
python -m uvicorn cidade360.main:app --host 127.0.0.1 --no-access-log --reload

# Linux/macOS:
PYTHONPATH=apps/api/src python -m uvicorn cidade360.main:app --host 127.0.0.1 --no-access-log --reload
```

- Catálogo web responsivo: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/api/v1/health`
- Readiness: `http://127.0.0.1:8000/api/v1/ready` (consulta limitada de leitura ao catálogo)
- Metadados: `http://127.0.0.1:8000/api/v1/meta`
- Catálogo: `http://127.0.0.1:8000/api/v1/cities`; detalhe de um UUID: `/api/v1/cities/{cityId}`; proveniência: `/api/v1/cities/{cityId}/provenance`.
- Swagger: `http://127.0.0.1:8000/api/v1/docs`
- OpenAPI: `http://127.0.0.1:8000/api/v1/openapi.json`

O catálogo requer um PostgreSQL/PostGIS já migrado e o DSN explícito em
`CIDADE360_DATABASE_DSN` (variável de ambiente, nunca versione o valor).
Use uma conta com leitura apenas nas colunas públicas necessárias; o script de papéis descartáveis em `infrastructure/database/tests/cities_api_reader.sql` demonstra as permissões mínimas verificadas no CI.
A API v1 rejeita parâmetros de consulta repetidos (mesmo com valores iguais) ou não declarados para a rota com HTTP 422, sem reproduzir os nomes ou valores recebidos e sem consultar o catálogo. Envie apenas filtros documentados, uma única vez cada; um erro de digitação não deve ampliar silenciosamente o resultado.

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

### Busca local de lugares

Com banco provisionado e leitor restrito, consulte
`/api/v1/categories` e `/api/v1/places?city_id=<UUID>`.
Use o UUID de uma cidade retornada pelo catálogo; a busca aceita categoria,
texto, paginação e latitude/longitude/raio em metros. Apenas lugares ativos
com categoria e fonte ativas aparecem. Consulte os
[contratos da API](docs/api/CONTRATOS_API_V1.md) para filtros e permissões.
Para teste de localização, execute Uvicorn com `--no-access-log` e
evite registrar URLs de busca em intermediários. Erros de validação HTTP 422
identificam o campo e o tipo de falha, sem repetir a entrada rejeitada;
recebem `Cache-Control: no-store`. Isso não apaga URLs de logs, histórico
do navegador ou ferramentas externas. Exemplos são fictícios;
não há catálogo real provisionado nem consulta a serviços externos.

### Consultar preços observados

O endpoint `GET /api/v1/prices/compare` exige `city_id`, `item_key` normalizada, `unit` e `currency` (três letras ASCII maiúsculas). Compara apenas a última observação verificada elegível por lugar, com validade explícita futura; não reutiliza preço mais antigo se essa observação expirou ou não possui validade. Ordena por valor decimal, sem conversão entre moedas ou unidades. A fonte e o instante de observação acompanham cada resultado; não há garantia de preço ou estoque atual. Consulte o [contrato](docs/api/CONTRATOS_API_V1.md).

A seleção `GET /api/v1/products?city_id=<UUID>` deriva chaves de itens/unidades/moedas das observações locais publicadas, sem alegar catálogo mestre de produtos. `GET /api/v1/places/{placeId}/prices` consulta histórico por chave, unidade e moeda, com período opcional e paginação; inclui observações expiradas, desatualizadas ou estimadas identificadas pelo estado e origem, não preços atuais garantidos.

### Cadastro administrativo local de lugares

O operador autorizado pode cadastrar um candidato (estado `PENDING`) sem
expor uma operação pública de escrita. Configure um banco local descartável,
a função de submissão de menor privilégio e a variável separada de conexão;
use o [guia de cadastro e revisão](docs/database/CADASTRO_LOCAL.md).
A entrada aceita apenas nome público, município, categoria, fonte e ponto
geográfico. A API leitora não publica candidatos antes da revisão independente.

### Submissão administrativa local de observações de preço

O [guia de submissão de preços](docs/database/CADASTRO_PRECOS_LOCAL.md) explica
como utilizar a identidade de escrita separada em PostgreSQL local. A CLI
aceita valor decimal em string, chave, moeda e unidade exatas, fonte e instantes
explícitos. Use `--validate` para conferir o JSON localmente, sem credenciais,
consulta ou gravação no banco; o modo `--apply` (ou o comando legado sem
opção) insere uma observação pendente sem sobrescrever o histórico.
A leitura não muda até a revisão independente. A comparação continua exigindo
fonte não estimada e validade futura explícita, sem prometer preço atual.

### Catálogo web responsivo local

Abra a página raiz após iniciar a API em loopback com catálogo provisionado.
A interface consulta municípios (nome/UF/IBGE), lugares (nome/categoria/raio
opcional com coordenadas fornecidas manualmente), detalhe e fonte do lugar,
seleção de produto por combinação chave/moeda/unidade ou por definição mestre revisada, comparação vigente e histórico publicado no modo legado. Listagens são paginadas; dados vazios ou indisponíveis
recebem aviso explícito. Se uma página falhar, **Tentar novamente** repete os mesmos filtros e o mesmo deslocamento (sem reiniciar a listagem). Ao acionar a paginação ou nova tentativa com foco no botão, o foco segue para o estado dos resultados antes de desativar os controles; Tab alcança os novos cartões ou os controles disponíveis, sem retornar ao início da página. Ao carregar mais categorias, o foco permanece na região de estado da consulta, inclusive em caso de falha ou na última página; a mensagem informa o total de categorias únicas carregadas. Preços permanecem strings decimais, sem conversão.
A web não solicita GPS, não armazena consultas e não depende de CDNs ou serviços
externos. Não use coordenadas pessoais; mantenha os logs de acesso HTTP
desabilitados nesta interface local, pois o filtro envia parâmetros de consulta.

Veja [guia de execução e testes de navegador](docs/architecture/CATALOGO_WEB_LOCAL.md).
A interface não é um cliente móvel publicado nem inclui contas, administração,
reservas, fontes reais ou rotas novas; o comparador CLI original continua separado.

### Provisionar municípios com fonte oficial

Use o [guia de importação municipal IBGE](docs/database/IMPORTACAO_IBGE.md).
A CLI valida um snapshot local, calcula SHA-256, informa cobertura por UF e
permite uma aplicação explícita no banco local com identidade de menor
privilégio. Não altera cidades existentes, não infere fuso, coordenadas,
limites municipais ou dados comerciais. A data declarada da coleta e o hash
ficam associados aos novos municípios; a API expõe proveniência separadamente.
O arquivo de dados oficial não acompanha o repositório.

### Provisionar categorias-piloto e cadastrar fontes

O [guia de taxonomia e fontes](docs/database/PROVISIONAMENTO_CATALOGO.md)
explica como validar e aplicar a taxonomia própria (7 categorias-raiz,
14 subcategorias) com uma identidade local exclusiva e sem sobrescrever
registros existentes. Outra identidade submete metadados de fontes
explicitamente (tipo, atribuição, URL e termos/licença quando informados).
Novas fontes permanecem inativas até revisão por operador independente;
a existência de URL não constitui aprovação de direitos. O catálogo de
lugares e preços não recebe dados comerciais reais automaticamente.


### Cadastro mestre e comparação por equivalência revisada

O [guia de produto mestre](docs/database/PRODUTOS_MESTRE.md) apresenta
o cadastro local de uma definição neutra, variante e unidade exata, seguido
da submissão de uma equivalência de chave observada por fonte. Um operador
independente revisa cada candidato. `GET /api/v1/product-masters` lista
definições revisadas; `GET /api/v1/product-masters/{productId}/prices?city_id=<UUID>&currency=BRL`
compara somente equivalências aprovadas naquela unidade e moeda, a partir
do instante de vigência explícito. Não há inferência por nome, conversão,
preços reais, alteração de registros legados ou interface administrativa pública.
Na seção de preços da web, escolha “Produto mestre revisado” no seletor de modo. A lista geral apresenta nome, variante e unidade; a comparação exige município e moeda explícitos. A seleção por chave observada permanece identificada como legado, sem presumir equivalência. Histórico permanece disponível no modo legado.


### Limites municipais

O [guia de limites IBGE](docs/database/LIMITES_IBGE.md) explica a importação
offline de uma feição GeoJSON de código municipal conferido, com SHA-256,
versão da API, instante de coleta e validação PostGIS. O cadastro local de
lugares consulta o limite disponível sem sobrescrever os limites legados.
A API distingue limite desconhecido, legado e snapshot simplificado, sem
expor geometria. A edição histórica anual continua separada da geofence ativa:
uma cidade que tem somente o recorte anual permanece com limite desconhecido
e uma submissão local continua pendente, sem verificação de limite. O cadastro
recusa identidades com leitura, alteração, exclusão, truncamento ou inserção
em colunas de lugares além da lista permitida. O limite simplificado não substitui divisa jurídica ou
garantia de precisão; não se distribui a geometria oficial no repositório.


### Importar instituições públicas

O [guia de importação de lugares públicos](docs/database/IMPORTACAO_LUGARES_PUBLICOS.md)
descreve a ingestão local de pacotes normalizados, com fonte pública e
licença revisadas, geofence obrigatória, hashes, proveniência e aprovação
individual. Repetições preservam os lugares; conflitos e dados inválidos
desfazem o lote. Não há adaptador automático nem lugares reais distribuídos. A pesquisa SEMURB/CNES não confirmou licença específica de redistribuição. Um candidato Wikidata CC0 foi validado em banco descartável, sem publicação; as verificações automatizadas usam instituições fictícias. O projeto não
está pronto para comercialização ou distribuição externa.

### Recuperação e proveniência

- [Ensaio de recuperação local](docs/database/RECUPERACAO_LOCAL.md): procedimento e limites para backup lógico do catálogo.
- [Alternativa anual MMD 2023](docs/database/LIMITES_IBGE.md#alternativa-anual-verificada-mmd-2023-rn): nota de licença, validador local e armazenamento histórico opcional numa tabela separada, sem alterar o limite ativo ou a API v3.
