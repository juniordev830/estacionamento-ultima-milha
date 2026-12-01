# Cidade 360 — segurança, privacidade e dados

## Princípios

1. Coletar o mínimo necessário para a finalidade informada.
2. Permitir descoberta por cidade/endereço sem solicitar GPS preciso.
3. Pedir permissão explícita antes de acessar localização do dispositivo.
4. Evitar armazenar histórico de coordenadas precisas por padrão.
5. Manter segredos em variáveis de ambiente ou serviço de segredos.
6. Validar entradas de usuário e payloads de provedores externos.
7. Aplicar permissões mínimas a aplicações, banco e CI.
8. Registrar alterações relevantes em dados comerciais e preços.
9. Exibir fonte, instante da observação e status de verificação.
10. Definir retenção, exclusão, atendimento a titulares e resposta a incidentes antes do lançamento.

## Dados de localização

Coordenadas podem revelar residência, trabalho e hábitos. Não devem aparecer em logs de aplicação, URLs públicas, relatórios de CI ou analytics sem necessidade e proteção. Se uma funcionalidade exigir localização persistente, documentar finalidade, base legal, retenção, controle de acesso e opção de exclusão.

## Dados de terceiros

Cada conector deve documentar termos, licença, atribuição, quotas, limites de armazenamento e política de atualização. A disponibilidade de um endpoint público não significa autorização para copiar ou redistribuir seus dados.

## Preços e confiabilidade

Preço precisa estar associado a moeda, unidade, estabelecimento, fonte e data de observação. Dados estimados devem ser identificados como estimativa. O sistema não deve inferir disponibilidade ou preço atual a partir de registros antigos.

## Checklist pré-lançamento

- [ ] Inventário de dados pessoais e fluxos.
- [ ] Política de privacidade e termos revisados.
- [ ] Consentimento de localização implementado.
- [ ] Retenção e exclusão automatizadas.
- [ ] Controle de acesso e auditoria testados.
- [ ] Gestão e rotação de segredos.
- [ ] Rate limiting e proteção contra abuso.
- [ ] Plano de resposta a incidentes.
- [ ] Revisão de licenças e atribuição de fontes.
