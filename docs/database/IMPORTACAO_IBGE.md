# Importar municípios do IBGE — operação local explícita

## Fonte e escopo

Fonte oficial: [API Localidades — municípios](https://servicodados.ibge.gov.br/api/v1/localidades/municipios).
A [tabela oficial de códigos municipais](https://www.ibge.gov.br/explica/codigos-dos-municipios.php)
registra geocódigos de sete dígitos, cujos dois primeiros identificam a UF.
O snapshot fornece nome, código e estrutura regional, não fuso horário
ou limites geográficos. A CLI não envia requisições ao IBGE, não aceita URL
arbitrária, não provisiona lugares ou preços e não inclui um arquivo real
no repositório. O operador é responsável por obter o arquivo da fonte
oficial, conferir as condições de uso e registrar corretamente a data de coleta.

Verificação em 24/12/2026 UTC: a URL oficial respondeu HTTP 200, 2.470.039 bytes,
5.571 registros estruturais distribuídos nas 27 UFs. Houve um registro
com microrregião nula, Boa Esperança do Norte (MT), com UF disponível pela
região imediata. O parser validou os registros; um teste separado em banco descartável local
importou os 5.571 registros, confirmou 5.571 códigos distintos e 27 UFs,
fuso e limites NULL em todos, Natal/RN 2408102 e repetição idempotente
(0 novos, 5.571 preservados, uma única importação). A coleta e a base
de teste não foram publicadas nem adicionadas ao repositório.
Isso descreve o snapshot observado, não uma contagem legal permanente
de municípios nem garantia de cobertura futura.

## Preparar banco e obter snapshot

Para a importação municipal, aplique as migrações 0001 e 0002, nessa ordem; para o catálogo completo, aplique também 0003, 0004 e 0005. Use banco de desenvolvimento
local selecionado pelo operador. A migração 0002 pode ser reaplicada ao esquema conhecido; não corrige divergências manuais. A segunda não altera fuso, nomes, coordenadas,
limites, IDs ou timestamps existentes. A conexão de leitura precisa das
colunas já autorizadas mais `cities.ibge_import_id` e
`ibge_municipal_imports(id,source_url,payload_sha256,record_count,retrieved_at,imported_at)`
para o novo endpoint; conceda apenas essas colunas ao leitor local. O script
`tests/cities_api_reader.sql` demonstra os privilégios na base descartável.

Aplique, uma vez por cluster, como administrador,
`infrastructure/database/import_ibge_role.sql` e conceda a associação
`cidade360_ibge_importer` somente a uma identidade LOGIN local dedicada,
sem propriedade de tabelas, superuser ou acesso de alteração/exclusão.
Configure `CIDADE360_IBGE_IMPORT_DSN` no ambiente com host literal
`127.0.0.1`, porta, banco e usuário de importação; não use túnel, credencial
de leitura, de submissão de lugares ou preços. Nunca versione segredos.

Exemplo de **obtenção manual** (execute apenas quando decidir atualizar
o snapshot de desenvolvimento, mantenha o arquivo fora do Git):

```bash
export IBGE_SNAPSHOT="/caminho/local/fora-do-git/municipios.json"
curl --fail --silent --show-error --max-time 30 --max-filesize 8000000 \
  --proto '=https' -o "$IBGE_SNAPSHOT" \
  https://servicodados.ibge.gov.br/api/v1/localidades/municipios
date -u +%FT%TZ
```

Registre também o status HTTP e confirme que o resultado é JSON da fonte
esperada; o hash não autentica sozinho a origem do documento. Não utilize
um arquivo de origem desconhecida ou registre uma data de coleta fictícia.

## Validar primeiro, aplicar depois

```bash
PYTHONPATH=apps/api/src python -m cidade360.import_ibge --validate < "$IBGE_SNAPSHOT"
```

Modo validação não acessa rede nem banco. Exibe SHA-256 dos bytes, quantidade,
distribuição por UF e se há as 27 UFs. A existência das 27 siglas **não**
prova completude; compare a cobertura com a documentação oficial e não use
uma resposta parcial como catálogo nacional. A CLI permite snapshots
parciais explicitamente conferidos; ela não remove municípios ausentes.
A entrada deve ser um array UTF-8 de até 8 MB, 1–10.000 registros, sem chaves
JSON repetidas, ID inteiro de sete dígitos não repetido, nome válido e UF
oficial coerente com o prefixo do código e ambos os caminhos regionais
presentes (quando um caminho é nulo, usa o outro). Não usa a UF do prefixo
isoladamente, não completa valores ausentes.

Após conferir o arquivo e o hash, execute explicitamente:

```bash
PYTHONPATH=apps/api/src python -m cidade360.import_ibge --apply \
  --expected-sha256 '<SHA-256 exibido na validação>' \
  --retrieved-at '<instante de coleta ISO 8601 com fuso>' < "$IBGE_SNAPSHOT"
```

O SHA precisa coincidir exatamente e a data declarada não pode ser futura.
Uma transação serializável insere apenas códigos ausentes; código existente
com nome e UF iguais é preservado integralmente, inclusive UUID, fuso,
limite, timestamps, lugares relacionados e proveniência anteriores. Nome ou
UF divergente para código existente, ou nome/UF homônimo em registro sem
código, exigem reconciliação humana e rejeitam o lote integral. Não atualiza
ou exclui cidades. Dados de fuso e limite que não foram fornecidos permanecem
NULL em novas linhas; não assume fuso de São Paulo para todo o Brasil.
A identidade SQL dedicada só pode inserir as colunas previstas. Deve ficar
com operador local confiável; SQL direto pode contornar a validação da CLI.

Cada hash distinto tem um registro de origem imutável com URL, quantidade,
coleta declarada e instante de importação, associado aos municípios novos.
Repetir o mesmo hash conserva o lote, IDs e metadata. Uma representação de
bytes diferente gera registro distinto sem sobrescrever cidades ou
reassociar origem. Isso não comprova assinatura oficial do arquivo.
Código 0 confirma validação/aplicação, 2 indica entrada ou conflito cadastral
e 1 falha de banco ou conflito de transação sem sucesso confirmado.
Em falha incerta, confira estado e hash antes de repetir. Não automatize
reconciliação, atualização ou exclusão.

## Testes e limites

Os testes usam identidades SQL independentes e registros exclusivamente
fictícios; testam inserção, repetição, divergência, homônimo sem código,
preservação de dados anteriores, privilégios negativos e falha induzida
durante segunda inserção (reversão do lote e linha anterior). A consulta
`/api/v1/cities/{cityId}/provenance` retorna fonte e datas para os importados;
registros anteriores sem procedência retornam null, sem inventar origem.
A interface local exibe origem e data quando disponíveis. A validação e aplicação experimental do snapshot oficial em banco
descartável separado não implicam distribuição dos dados ou autorização
de redistribuição. Não há contas, fontes comerciais, moderação completa,
malhas municipais ou publicação externa neste incremento.
