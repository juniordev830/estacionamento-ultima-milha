# Produto mestre e equivalências explícitas (desenvolvimento local)

Um nome parecido não comprova equivalência. Uma definição mestre identifica
produto/serviço por chave neutra, categoria, nome público, variante explícita
(ex.: volume, composição, embalagem ou duração do serviço) e unidade de
comparação exata. Cada vínculo indica fonte específica, chave normalizada
da observação, unidade idêntica e instante inicial de vigência declarado.
Não há conversão de unidades/moedas, associação automática ou inferência
por nome. O mesmo trio fonte/chave/unidade não pode apontar a dois produtos.
Uma mudança de significado exige reconciliação humana; este MVP não oferece
edição, vigência retroativa automática ou reatribuição de vínculos.

1. Em desenvolvimento local, aplique migrações 0001 até 0004 na ordem.
   Execute `infrastructure/database/provision_products_role.sql` uma vez.
2. O DBA cria logins distintos de submissão e revisão. O operador de submissão recebe
   somente o grupo NOLOGIN `cidade360_product_submitter`; não recebe
   papel de revisão, propriedade de tabelas nem privilégio superusuário.
   Configure `CIDADE360_PRODUCT_REGISTRATION_DSN` com loopback literal;
   não versione credenciais.
3. Valide e submeta um JSON de produto pela entrada padrão:
   `PYTHONPATH=apps/api/src python -m cidade360.provision_products product --validate < produto.json`
   e repita com `--apply` para inserir. Exemplo fictício (UUID deve existir
   como categoria ativa no banco local):

```json
{"product_key":"cafe-exemplo-200ml","category_id":"10000000-0000-0000-0000-000000000001","name":"Café exemplo","variant":"200 mL, sem adicionais","unit":"copo de 200 mL"}
```

4. A saída informa UUID, número inserido e estado. Repetição idêntica preserva
   UUID e estado. Conflito não modifica dados. Uma categoria ativa e os
   metadados precisam ser examinados pelo revisor antes de ativação.
5. Um segundo operador de confiança recebe somente leitura de metadados
   e atualização das três colunas de revisão (exemplo de concessão,
   supondo login de revisão já criado pelo DBA):

```sql
GRANT USAGE ON SCHEMA public TO revisor_local;
GRANT SELECT, UPDATE(is_active,reviewed_at,review_basis)
ON public.product_masters,public.product_equivalences TO revisor_local;
```

   Deve confirmar identidade do produto, variante e unidade comparável,
   registrar critério não sensível e `reviewed_at=now()` e então definir
   `is_active=true` no UUID selecionado em uma transação. A restrição do
   banco exige data e justificativa não vazia. Revogar aprovação usa
   `is_active=false`. A revisão é operacional, não garantia de veracidade.
6. Submeta a equivalência somente após ativar o mestre e a fonte
   (fonte cadastrada e revisada pelo fluxo de fontes):

```json
{"product_id":"00000000-0000-0000-0000-000000000001","source_id":"00000000-0000-0000-0000-000000000002","item_key":"cafe-fonte-a","unit":"copo de 200 mL","observed_from":"2026-12-01T00:00:00-03:00"}
```

   UUIDs meramente ilustrativos, substitua pelos reais do banco local.
   Use `python -m cidade360.provision_products equivalence --validate` ou
   `--apply` com o mesmo PYTHONPATH e stdin. O revisor precisa confirmar
   que a chave nessa fonte tem significado e unidade equivalentes desde
   a data declarada. Não use uma data anterior sem evidência. Só a ligação
   ativa e revisada será usada pela comparação.

## Leitura

O leitor deve ter apenas SELECT nas colunas públicas necessárias, conforme
`infrastructure/database/tests/cities_api_reader.sql` (sem justificativa).
Consulte `GET /api/v1/product-masters?limit=20&offset=0`; os registros
pendentes/inativos não aparecem. Consulte `GET /api/v1/product-masters/{productId}/prices?city_id=<UUID>&currency=BRL`.
A seleção é municipal, fonte e categoria ativas, observações VERIFIED,
não estimadas nem futuras, vigentes desde a equivalência. Por lugar, utiliza
a última observação elegível e exige validade futura explícita, sem
fallback à anterior quando expirada. Original do item e proveniência de
cada observação permanecem no retorno. Não converte moeda ou unidade.

Os endpoints legados por chave observada não foram alterados e não garantem
equivalência semântica além da chave/unidade/moeda. O modo mestre é uma consulta opt-in pela API ou pelo seletor de modo na web local. A lista de definições é geral; a comparação sempre exige município e moeda. Histórico continua no modo legado. Nenhum dado
comercial foi fornecido. Nenhuma autorização para coleta externa, licença,
estoque ou preço atual é presumida. O modo é local e administradores
SQL privilegiados são de confiança; não há autenticação pública, auditoria
de identidade do revisor ou moderação de usuários neste estágio.
