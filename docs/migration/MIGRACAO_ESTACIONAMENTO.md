# Migração do Estacionamento Última Milha para Cidade 360

## Princípio

Evoluir o repositório sem apagar nem quebrar o comparador existente. A migração será incremental, com testes de caracterização e comparação dos resultados antes de mover cada responsabilidade.

## O que será preservado

- Validação de entradas JSON.
- Regras de teto de preço e caminhada.
- Soma de duração de carro e caminhada.
- Ordenação por tempo, preço ou caminhada.
- Geração de links Google Maps.
- Exportação CSV e proteção contra CSV Injection.
- Testes de regressão e documentação de privacidade.

## Destino arquitetural

- A lógica de comparação passa gradualmente para `apps/api/src/cidade360/modules/mobility/`.
- O CLI legado permanece disponível durante a migração.
- A API não deve importar diretamente o módulo CLI como regra de domínio final.
- Adaptadores de rota serão isolados dos critérios de comparação.

## Etapas

1. Registrar comportamento atual por testes de caracterização.
2. Criar módulos e contratos sem alterar o CLI.
3. Extrair regras puras de comparação para serviço de domínio.
4. Fazer CLI e API chamarem o mesmo serviço.
5. Comparar resultados antigos e novos com os mesmos casos.
6. Só depois considerar descontinuação do CLI, mediante decisão explícita.

## Critérios para cada extração

- Teste legado permanece aprovado.
- Testes do novo serviço cobrem regras e limites.
- Nenhuma integração externa é chamada por teste unitário puro.
- Saídas existentes permanecem compatíveis ou a mudança é documentada.
- Nenhum arquivo antigo é removido antes de confirmar ausência de consumidores.
