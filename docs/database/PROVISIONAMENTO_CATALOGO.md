# Taxonomia piloto e registro local de fontes

## Preparar o banco

Aplique 0001, 0002 e 0003 na sequência em base local de desenvolvimento
selecionada. A migração 0003 preserva integralmente fontes preexistentes;
apenas as novas têm default inativo. A migração é reaplicável no esquema
versionado conhecido, não é reparo automático de divergências manuais.
Configure as duas funções NOLOGIN de
`infrastructure/database/provision_catalog_roles.sql` uma vez por cluster.
Crie identidades LOGIN locais independentes, com senhas fora do código,
associando uma a `cidade360_taxonomy_provisioner` e outra a
`cidade360_source_submitter`. Não conceda propriedade, superuser,
atualização, exclusão nem aprovação de fonte. Defina
`CIDADE360_TAXONOMY_DSN` e `CIDADE360_SOURCE_REGISTRATION_DSN` com host literal
`127.0.0.1`, porta, banco e usuário correspondente; não use túnel ou
credencial de API, de IBGE, de lugar ou de preço. Instale as dependências
em ambiente virtual conforme o README.

## Taxonomia própria do projeto

O piloto é uma taxonomia original de 21 categorias: sete raízes
(Alimentação, Comércio, Serviços, Mobilidade, Turismo, Saúde, Lazer e cultura)
com duas subcategorias próprias cada. Não é classificação oficial do IBGE,
não é lista de estabelecimentos, nem implica cobertura de serviços reais.

```bash
PYTHONPATH=apps/api/src python -m cidade360.provision_catalog --pilot-categories --validate
PYTHONPATH=apps/api/src python -m cidade360.provision_catalog --pilot-categories --apply
```

O modo de validação não acessa banco nem rede. A aplicação é transacional
serializável, insere pais antes de filhos, preserva UUID e registro existente
com mesma chave, nome, descrição e pai ativo. Divergências ou categoria piloto
inativa interrompem o lote para reconciliação humana, não são sobrescritas
ou reativadas. A resposta informa quantidades inseridas/preservadas e
UUID por slug para usar em cadastros de lugar. Não cria lugares ou preços.
O filtro web exibe caminhos hierárquicos quando os ancestrais estão carregados.

## Submeter metadados de uma fonte

Use informações verificáveis e públicas, nunca credenciais, nomes pessoais
ou evidências confidenciais. O exemplo abaixo é apenas fictício, não uma
fonte licenciada real:

```bash
PYTHONPATH=apps/api/src python -m cidade360.provision_catalog --source --validate <<'JSON'
{"registry_key":"fonte-ficticia-local","name":"Fonte fictícia de teste",
 "source_type":"MANUAL","base_url":null,"attribution":"Apenas exemplo fictício",
 "license_url":null,"terms_url":null}
JSON
```

Troque `--validate` por `--apply` somente após revisar o JSON e selecionar
a base local. A CLI exige um objeto JSON UTF-8 até 16 KiB, campos completos
e explícitos (URL/licença/termos podem ser null, sem presumir informação
ausente), sem campos extras, chaves repetidas ou caracteres de controle.
A chave estável deve ser minúscula ASCII, formada por letras/dígitos com
separadores opcionais hífen, ponto ou sublinhado. Tipos aceitos:
PUBLIC, PARTNER, BUSINESS, COMMUNITY, PROVIDER, MANUAL e ESTIMATED.
Atestado de atribuição é obrigatório; URL presente deve ter sintaxe HTTPS
limpa, hostname de domínio, sem porta alternativa, credenciais, query ou
fragmento. Isso é apenas validação de sintaxe: não resolve DNS, não visita
links, não verifica licenças nem afirma autorização de uso. O operador deve
evitar endereços privados, segredos ou dados pessoais em qualquer campo.

A submissão registra uma fonte **inativa**; não cria conectores e não
habilita preços ou lugares na API. A mesma chave + metadados preserva a
fonte existente e seu estado (inclusive se posteriormente aprovada).
Metadados divergentes ou fonte legada homônima do mesmo tipo exigem
reconciliação humana, sem sobrescrita. Código 0 indica validação/aplicação,
2 entrada ou referência/conflito inválido e 1 falha de banco sem sucesso
confirmado. Erros não ecoam metadados privados. Em falha incerta, confira a
chave antes de repetir. O operador local confiável pode contornar a
validação com SQL direto; nunca compartilhe a credencial de submissão
com clientes da API.

## Revisão independente: não aprovar por existir URL

Antes de habilitar fonte, outro operador deve confirmar a identidade e origem,
termos atuais, licenças ou outra base legítima de uso, atribuição, âmbito da
autorização, quotas e limites de retenção aplicáveis. Não invente licença nem
considere nulos como autorização. Fontes sem evidência continuam inativas.
Para uma fonte com chave de registro, o banco exige `reviewed_at` e
`review_basis` antes de permitir estado ativo. A justificativa descreve
evidência administrativa não confidencial e não aparece na API pública.
O default da fonte é inativo, e a identidade de submissão não pode aprovar,
alterar, excluir ou ler justificativas de revisão.

Uma sessão diferente, autorizada pelo administrador com privilégios mínimos
de revisão (o CI demonstra a separação usando apenas colunas destinadas à
revisão), pode confirmar o estado e registrar justificativa e instante de
revisão. Por exemplo, somente depois de verificar os direitos e selecionar
a fonte pelo UUID, o administrador pode criar um grupo local sem LOGIN e
conceder ao revisor independente:

```sql
CREATE ROLE cidade360_source_reviewer NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_source_reviewer;
GRANT SELECT (id,registry_key,name,source_type,base_url,attribution,license_url,terms_url,
              is_active,reviewed_at,review_basis),
      UPDATE (is_active,reviewed_at,review_basis)
    ON public.data_sources TO cidade360_source_reviewer;
```

Associe esse grupo apenas à identidade LOGIN separada do revisor, nunca à
identidade de submissão. Em sessão `psql` explicitamente local e autorizada,
com variáveis `source_id` e `review_basis` definidas pelo operador após
a revisão real, a alteração pontual pode ser:

```sql
UPDATE public.data_sources
SET is_active = TRUE, reviewed_at = CURRENT_TIMESTAMP, review_basis = :'review_basis'
WHERE id = :'source_id'::uuid AND registry_key IS NOT NULL AND NOT is_active;
```

Confira que exatamente uma linha foi alterada; não execute por padrão ou
com evidência fictícia. Não existe aprovação automática ou fluxo de
moderação de produção.
A ativação da fonte não verifica estabelecimento nem observação de preço:
cada lugar e preço ainda percorre suas próprias submissões pendentes e
revisões. ESTIMATED continua fora da comparação vigente mesmo quando a
fonte está ativa. A API e web exibem apenas fontes de resultados publicados,
com nome, tipo, atribuição, licença/termos quando informados e timestamps do
dado, nunca o parecer administrativo.

## Lacunas e testes

O catálogo de produtos atual deriva combinações observadas de chave,
moeda e unidade. A taxonomia de lugares não é um cadastro mestre de
produtos: o mestre futuro precisa identificador canônico, unidade/quantidade,
variantes/embalagens e política de equivalência com revisão; não é adequado
inventar equivalências de nomes ou converter unidades sem requisito.

A CI usa exclusivamente identidades e dados fictícios: migração 0003 duas
vezes sobre registro legado ativo, preservação de identidade, rollback
induzido tarde no lote de categorias, teste de conflito e não sobrescrita,
idempotência, permissões negativas, fonte pendente e revisão independente
obrigatória; a cadeia fonte → lugar → preço é testada com CLI e API reais
em PostGIS descartável, com observações fictícias. O teste Chromium desktop/mobile `catalog.browser.cjs
--pilot-catalog` confere categoria hierárquica, fonte revisada e valor publicado.
Nenhum dado comercial ou
licença real está cadastrado, redistribuição e implantação externa ainda
não aprovadas.
