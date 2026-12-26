# Submissão local de observações de preço

O registro é local e administrativo. Não é API pública de escrita nem
cadastro mestre de produtos. Use somente informações observadas legitimamente
em lugar público, com fonte autorizada, conforme seus termos e licença.

## Preparação

1. Selecione explicitamente um PostgreSQL/PostGIS local de desenvolvimento
   com as migrações 0001–0003 em sequência, lugares, categorias e fontes já provisionados. Veja [taxonomia piloto e revisão de fontes](PROVISIONAMENTO_CATALOGO.md).
2. Como administrador, aplique `infrastructure/database/register_prices_role.sql`
   uma única vez (funções PostgreSQL são compartilhadas pelo cluster).
3. Crie uma identidade LOGIN exclusiva, conceda somente a associação
   `cidade360_price_submitter` e configure sua senha local fora do código.
   Não conceda propriedade, superuser, acesso às observações existentes,
   exclusão, alteração ou inserção de estados de verificação.
4. Configure `CIDADE360_PRICE_REGISTRATION_DSN` (host literal
   `127.0.0.1`, porta, banco e usuário de submissão local). Não use túnel
   para um banco remoto, credencial da API ou credencial de criação de lugares.
   Instale `requirements-api.txt` em ambiente virtual.

## Submeter observação

Exemplo exclusivamente fictício; use IDs existentes em seu banco e instantes
reais da observação, não os valores abaixo como se fossem dados de mercado:

```bash
PYTHONPATH=apps/api/src python -m cidade360.register_price --validate <<'JSON'
{"place_id":"30000000-0000-0000-0000-000000000001",
 "source_id":"20000000-0000-0000-0000-000000000001",
 "item_name":"Café fictício 500 g",
 "normalized_item_key":"cafe-500g",
 "unit":"pacote de 500 g",
 "currency":"BRL",
 "amount":"12.30",
 "observed_at":"2026-12-24T02:00:00-03:00",
 "valid_until":"2026-12-25T02:00:00-03:00"}
JSON
```

- O modo `--validate` só confere o formato e as regras locais. Não requer DSN,
  não consulta referências nem verifica permissões do banco, não registra
  observações. Responde apenas `{"valid": true}` quando válido. Para submeter o
  mesmo JSON, repita com `--apply` (o comando legado sem opção permanece
  equivalente a `--apply`). As opções são mutuamente exclusivas; opções
  desconhecidas são recusadas antes de ler o JSON.
- Um objeto JSON UTF-8 de até 16 KiB; sem chaves repetidas ou campos extras.
- `item_name` e `unit` são textos exatos sem caracteres de controle ou espaços
  nas extremidades. Chave normalizada deve ser fornecida pelo operador em
  ASCII minúsculo, letras/dígitos separados opcionalmente por hífen, ponto ou
  sublinhado. Use a mesma chave para produtos realmente equivalentes; não
  misture variedades ou embalagens. A chave é um identificador escolhido,
  não uma deduplicação ou validação automática de equivalência.
- Moeda é código de três letras ASCII maiúsculas, explícito. Unidade e moeda
  não são convertidas; devem ser idênticas às observações a comparar.
- `amount` deve ser **string** decimal positiva; 1 a 10 dígitos inteiros,
  até duas casas, sem sinal, zeros iniciais extras, notação científica,
  arredondamento ou JSON float. Intervalo representável 0,01–9.999.999.999,99.
- `observed_at` e, se informada, `valid_until` são instantes ISO 8601
  completos com segundos e fuso (Z ou deslocamento explícito). Instante de
  observação futuro é recusado pelo aplicativo e pelo banco; a validade deve
  ser posterior. A ausência de validade é permitida no histórico, mas nunca
  conta como preço comparável vigente.
- Lugar ativo, categoria ativa, fonte do lugar ativa e fonte da observação
  ativa são exigidos. A origem é a fonte cadastrada, não uma afirmação enviada
  no JSON. Uma estimativa continua identificável pela fonte e é excluída da
  comparação vigente mesmo após revisão.

A transação acrescenta uma nova linha PENDING: não atualiza valores anteriores.
Resposta da submissão: ID e estado, sem ecoar dados. Código 0 indica validação
ou submissão conforme o modo selecionado, 2 entrada ou referência/identidade
inválida, 1 falha do banco sem sucesso confirmado. Em
resultado incerto, confira a inserção com o administrador antes de repetir.

## Revisão independente e leitura

O administrador revisa a observação pelo ID, confere equivalência de produto,
unidade, moeda, quantidade, origem e instante com a evidência obtida
legitimamente. Somente depois uma sessão de revisão separada e autorizada deve
alterar `verification_status` para VERIFIED; o operador de submissão não pode alterar estados
nem ler, alterar ou excluir as observações. A ferramenta também recusa a
identidade de submissão se tiver privilégios adicionais de leitura, atualização,
exclusão ou publicação nas observações. A credencial SQL é exclusivamente
para operador local confiável: o acesso SQL direto pode contornar validação
do aplicativo, e nunca deve ser oferecido a usuários da API.

Enquanto PENDING, a observação não aparece na seleção de produtos, no histórico
publicado ou na comparação. Após revisão, o histórico mantém ambos os registros
e a comparação usa apenas o mais recente elegível por lugar e combinação exata,
com validade explícita ainda vigente; não substitui o histórico, não garante
estoque, oferta ou preço de mercado. Sem integração de fontes reais, trilha
completa de auditoria de revisão, painel de moderação ou publicação externa.

A CI usa identidades descartáveis para submissão e revisão, além do leitor,
valida as ACLs diretamente e executa a CLI e consultas HTTP com PostgreSQL/PostGIS
e dados fictícios.
