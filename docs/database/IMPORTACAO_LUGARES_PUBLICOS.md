# Importação local de lugares públicos — preparação, não cobertura

## Pesquisa de fontes (24/12/2026)

- [SEMURB Natal — Sistema de Informações](https://natal.rn.gov.br/semurb/sistemas-de-info):
  o portal municipal disponibiliza downloads de dados geográficos e
  alerta sobre a responsabilidade de terceiros por alterações. Não
  identifiquei licença específica para redistribuição comercial dos
  registros de lugares públicos. As camadas de licenciamento podem
  conter informações particulares; não as importe como lugares.
- [Ministério da Saúde — Dados Abertos](https://www.gov.br/saude/pt-br/acesso-a-informacao/dados-abertos):
  descreve dados abertos com atribuição e licença aberta. O
  [conjunto UBS](https://dadosabertos.saude.gov.br/dataset/unidades-basicas-de-saude-ubs)
  indica registros do CNES e recursos JSON. O texto de licença específico
  não foi confirmado; a consulta aos metadados oficiais
  [package_show](https://dadosabertos.saude.gov.br/api/3/action/package_show?id=unidades-basicas-de-saude-ubs)
  retornou HTTP 503 nesta verificação. Não baixamos os registros, nem
  presumimos licença, formato de coordenadas, completude ou natureza pública
  de todos os estabelecimentos.

Nenhuma fonte real foi ativada nem dataset redistribuído. O código não
consulta rede, não faz scraping, não usa API paga e não traduz campos de
um provedor não validado. Para um futuro adaptador, confirme licença
específica, atribuição, dicionário, edição/competência, qualidade de
coordenadas e natureza institucional pública. Exclua dados privados,
nomes de pessoas físicas, contatos, endereços e identificadores pessoais
antes de criar o arquivo normalizado. O rótulo PUBLIC_INSTITUTION é uma
declaração de curadoria, não uma classificação automática confiável.

## Fluxo local

1. Aplique 0001–0006; provisione categorias e fonte com
   `cidade360.provision_catalog`. O revisor independente deverá conferir
   os direitos e ativar uma fonte do tipo PUBLIC, com chave de registro,
   base_url (página do dataset), license_url explícita e atribuição.
   URL sintaticamente válida não comprova autorização. Bases sem licença
   específica confirmada ficam inativas; o importador rejeita fonte
   ausente, pendente, legada sem revisão ou licença divergente.
2. Provisione município pelo código IBGE e limite geográfico previamente
   verificado. Importação em lote requer geofence válida conhecida,
   diferentemente da submissão individual que pode informar limite
   desconhecido. O limite simplificado IBGE não certifica divisa jurídica.
3. Execute uma vez `infrastructure/database/import_public_places_role.sql`
   e configure login separado, membro exclusivo do papel sem login
   `cidade360_public_place_importer`, por meio de
   `CIDADE360_PUBLIC_PLACE_IMPORT_DSN` em 127.0.0.1. Não conceda acesso
   a aprovações, leitura de lugares, alteração ou exclusão dos registros.
   Para revisão de candidatos, um operador independente de confiança
   pode consultar apenas campos necessários e aprovar via fluxo existente;
   não reúna as duas identidades.
4. Curador autorizado prepara arquivo JSON estrito com até 500 registros
   e 2 MB. Registre SHA-256 **do arquivo original do provedor**, data
   declarada de coleta, edição/competência e identificador oficial de
   cada instituição (não use CPF ou outros identificadores pessoais).
   Exemplo exclusivamente fictício; URLs example.invalid não são fontes/licenças reais:

```json
{"source_id":"82000000-0000-0000-0000-000000000002","ibge_code":"2499901","dataset_url":"https://example.invalid/dataset","license_url":"https://example.invalid/license","dataset_version":"fixture-v1","upstream_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","retrieved_at":"2026-01-01T00:00:00Z","records":[{"provider_id":"fixture-institution-a","category_slug":"equipamentos-publicos-fixture","name":"Unidade pública fictícia A","latitude":-4.95,"longitude":-34.95,"kind":"PUBLIC_INSTITUTION"}]}
```

   Hash original e data são declarações do operador; a rotina não baixa
   nem autentica a origem. O hash do pacote normalizado é calculado pelo
   script para detecção de alteração. Valide e confira o hash:

```bash
PYTHONPATH=apps/api/src python -m cidade360.import_public_places --validate < lugares.json
PYTHONPATH=apps/api/src python -m cidade360.import_public_places --apply --expected-sha256 HASH_CONFERIDO < lugares.json
```

   A transação serializável verifica fonte/licença exatas, categoria ativa,
   município/UF coerentes e `ST_Covers` no limite disponível. Insere
   candidatos PENDING e proveniência do primeiro ingresso; qualquer erro
   desfaz o lote. Repetição por fonte e ID institucional preserva o lugar
   e a proveniência anterior; alterações de nome, coordenada, categoria
   ou município exigem resolução humana, sem sobrescrita automática.
   Não deduplica instituições entre fontes nem revalida registros antigos.
   Aprovação exige conferência humana dos dados, não apenas geometria.
5. Após revisão individual, o lugar pode ser encontrado pelos endpoints
   existentes. `GET /api/v1/places/{placeId}/import-provenance` retorna URL,
   versão, atribuição, licença, hashes e instantes, sem ID original do
   provedor nem hash individual; para lugares manuais, campos ausentes
   ficam nulos. Candidatos não publicados retornam 404, como o detalhe.
   Fonte/categoria inativa não publica registros. Permissões do leitor
   devem seguir o script mínimo de teste, sem acesso aos IDs de origem.

## Limitações para distribuição comercial

A integração técnica local não resolve obtenção/licenciamento de dados
reais, verificação humana de instituições, atualidade do catálogo,
reconciliação entre fontes, gestão de correções e retirada de dados.
A aplicação ainda requer autenticação/autorização operacional, trilha de
auditoria de identidades e aprovações, backup/recuperação, gestão de
segredos, políticas de privacidade e segurança de implantação, monitoramento,
e validação de UX/dispositivos e distribuição. Nenhuma publicação externa,
disponibilidade permanente, preço real ou conformidade jurídica é prometida.
