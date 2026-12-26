# Cadastro local de pontos de interesse

Este incremento é somente para operadores autorizados em PostgreSQL/PostGIS
local de desenvolvimento. Não é um endpoint público, serviço de autenticação,
fluxo de titularidade empresarial ou moderação pronta para produção.

## Preparação

1. Em banco local selecionado explicitamente, aplique as migrações 0001–0007 em sequência e provisione
   municípios, categorias e fontes autorizadas. Veja [taxonomia piloto e revisão de fontes](PROVISIONAMENTO_CATALOGO.md). O catálogo não vem com dados reais.
2. Como administrador, aplique `infrastructure/database/register_places_role.sql`
   uma vez (funções PostgreSQL são compartilhadas pelo cluster). Crie uma
   identidade LOGIN exclusiva de submissão com senha local fornecida pelo operador
   e conceda a ela somente a associação `cidade360_place_submitter`; não conceda
   propriedade de tabelas, superuser ou permissões adicionais.
3. Configure `CIDADE360_REGISTRATION_DSN` com host `127.0.0.1`, porta, banco e
   a identidade LOGIN de submissão. Forneça o segredo pelo ambiente local,
   nunca por arquivo versionado. Não use a conexão leitora
   `CIDADE360_DATABASE_DSN` nem encaminhamento para banco remoto.
4. Instale as dependências de `requirements-api.txt` em ambiente virtual.

## Validar antes de submeter

Use `--validate` para conferir o JSON localmente, sem DSN, conexão ou
gravação. Para uma entrada válida, o retorno é somente `{"valid": true}`
(código 0); uma entrada inválida retorna código 2 sem reproduzir os valores.
A validação não comprova existência dos IDs, natureza pública do local,
autorização da fonte, pertencimento ao município ou permissões SQL: essas
checagens exigem a submissão e a revisão independente. O comando
`--help` lista as opções; argumentos desconhecidos, abreviados ou
`--validate --apply` juntos são recusados antes de ler a entrada.

## Submeter candidato

Exemplo fictício (IDs devem corresponder aos registros do banco local):

```bash
PYTHONPATH=apps/api/src python -m cidade360.register_place --apply <<'JSON'
{"city_id":"00000000-0000-0000-0000-000000000001",
 "category_id":"10000000-0000-0000-0000-000000000001",
 "source_id":"20000000-0000-0000-0000-000000000001",
 "name":"Estabelecimento fictício",
 "latitude":-5,"longitude":-35}
JSON
```

O modo original sem opção continua equivalente a `--apply`. Para apenas
validar o exemplo acima, substitua `--apply` por `--validate`.

A entrada JSON UTF-8 única tem limite de 16 KiB, campos desconhecidos e chaves
duplicadas são recusados. Coordenadas são números finitos (-90…90, -180…180).
O operador deve atestar que o nome e o ponto correspondem a um local público,
com fonte autorizada. Endereços, contatos, notas pessoais, horários e outros
campos ficam de fora deste incremento. Município deve existir, categoria e
fonte devem estar ativos. Se houver limite municipal válido, o ponto precisa
estar dentro ou sobre o limite (ST_Covers); caso contrário o cadastro falha.
Se não houver limite cadastrado, a resposta indica explicitamente
`municipal_boundary_checked: false` e exige verificação manual.

A transação insere uma única linha, sem atualizar registros existentes. A
resposta devolve apenas ID gerado, estado `PENDING` e confirmação de limite
municipal; o código 0 significa inserção, 2 entrada/referência inválida e 1
falha de banco (nenhum sucesso confirmado). Erros não exibem valores ou DSN.
Não repita automaticamente em caso de resultado incerto: o administrador deve
conferir primeiro para evitar duplicatas. Nenhuma aprovação é automática.
A identidade de submissão não pode aprovar, alterar, excluir ou ler lugares
diretamente; o comando rejeita identidades com SELECT ou UPDATE de qualquer
coluna de lugares, DELETE ou TRUNCATE, ou INSERT fora de id, city_id,
category_id, source_id, name e location. Esse controle inclui permissões
herdadas e novas colunas por padrão. Os testes PostGIS usam identidades
descartáveis com concessões adicionais de leitura, inserção em last_verified_at
e truncamento e verificam rejeição sem cadastro. A restrição é para operadores locais confiáveis, não um controle
contra clientes SQL com a credencial de submissão (que podem contornar a
validação do aplicativo); nunca expor essa credencial aos usuários da API.

## Revisão independente

O administrador revisa o candidato pelo ID retornado, confirma localização
municipal, legitimidade e termos da fonte, natureza pública e ausência de
dados pessoais. Só após confirmar o registro, uma sessão separada autorizada
pode alterar o estado para `ACTIVE`, registrar `last_verified_at` e
`updated_at` com instante atual; candidatos incorretos permanecem não
publicados. A identidade de submissão não tem essas permissões. Não existe
interface de moderação/auditoria completa neste incremento. A API somente
leitura usa sua própria credencial e exibe apenas lugares ativos com categoria
e fonte ativas; o candidato pendente não aparece sequer em consulta por ID.

A CI cria uma identidade de submissão e uma de revisão descartáveis, testa a
inserção com CLI, geofence, rejeição sem mudança, bloqueio real de permissões
SQL e publicação apenas por revisão explícita, com dados exclusivamente
fictícios. Não é evidência de autorização de fontes reais nem prontidão
para produção.
