# Cidade 360 — requisitos do produto

**Status:** proposta aprovada para implementação incremental  
**Versão:** 1.0  
**Produto:** plataforma de inteligência urbana para cidades brasileiras  
**Público:** moradores, turistas, viajantes e estabelecimentos parceiros

## 1. Visão

O Cidade 360 centraliza descoberta e comparação de informações urbanas: lugares, serviços, comércio, turismo, mobilidade e preços. A plataforma combina localização, dados de fontes identificadas e ferramentas de planejamento para apoiar decisões do usuário.

O produto não pretende substituir aplicativos de navegação ou diretórios existentes. Seu diferencial é organizar informações de múltiplas fontes, comparar alternativas e explicitar a confiabilidade e a data de atualização de cada dado.

## 2. Públicos e necessidades

- **Moradores:** descobrir serviços, comparar alternativas e acompanhar preços locais.
- **Turistas e viajantes:** entender uma cidade, encontrar serviços próximos e estimar despesas.
- **Estabelecimentos:** manter informações comerciais e preços atualizados.
- **Operação/moderação:** validar dados, tratar denúncias e acompanhar a qualidade das fontes.

## 3. Escopo funcional por domínio

### 3.1 Cidades e regiões

- Cadastrar municípios brasileiros usando o código IBGE quando disponível.
- Associar UF, país, fuso horário e limites geográficos.
- Cadastrar bairros e regiões subordinados a um município.
- Pesquisar por nome, UF, código IBGE e proximidade.

### 3.2 Lugares e categorias

- Cadastrar estabelecimentos e pontos de interesse.
- Organizar categorias e subcategorias hierárquicas.
- Registrar endereço, coordenadas, horários, contatos e fonte.
- Pesquisar por categoria, município, bairro, raio e texto.
- Distinguir estabelecimentos comerciais de pontos de interesse públicos.

### 3.3 Produtos, serviços e preços

- Registrar produtos e serviços com unidade de comparação explícita.
- Armazenar observações de preço sem sobrescrever o histórico.
- Registrar moeda, valor, unidade, origem e instante da observação.
- Distinguir dado verificado, informado por parceiro, comunitário, estimado ou desatualizado.
- Comparar apenas valores com unidade e escopo compatíveis.
- Não apresentar estimativas como preços confirmados.

### 3.4 Mobilidade

- Preservar o comparador de estacionamentos existente.
- Calcular rotas e estimativas por provedores configuráveis.
- Separar distância, duração de condução e caminhada.
- Exibir limitações e horário da estimativa de rota.

### 3.5 Turismo, planejamento e serviços

- Catalogar atrações, eventos, hospedagens, alimentação e serviços essenciais.
- Permitir favoritos e roteiros.
- Planejar despesas por categoria e período.
- Não prometer disponibilidade ou reserva sem integração confirmada com o operador.

### 3.6 Contas, parceiros e moderação

- Permitir consultas públicas básicas sem exigir conta.
- Oferecer contas para favoritos, contribuições e planejamento sincronizado.
- Oferecer perfil empresarial com propriedade e permissões verificadas.
- Registrar correções, denúncias e trilha de auditoria.

## 4. Requisitos não funcionais

- API versionada e documentada por OpenAPI.
- Paginação obrigatória em listagens potencialmente extensas.
- Validação em todas as fronteiras de entrada, inclusive respostas de terceiros.
- Erros HTTP com formato uniforme e mensagens sem detalhes internos.
- Persistência geográfica em PostgreSQL/PostGIS.
- Índices espaciais para consultas por proximidade.
- Segredos exclusivamente em variáveis de ambiente ou cofre apropriado.
- Localização precisa sob consentimento e pelo menor tempo necessário.
- Logs sem endereços residenciais, coordenadas precisas ou tokens desnecessários.
- Testes automatizados na CI para código legado e API.
- Observabilidade, backup e recuperação antes da abertura pública.
- Interface web responsiva e clientes móveis Android/iOS compartilhando contratos da API.

## 5. Qualidade e proveniência dos dados

Todo dado externo deve registrar sua fonte e, quando aplicável, instante de coleta, licença/termos, atribuição e identificador no provedor. Dados de preços precisam registrar observação, unidade, moeda e status de verificação.

Estados de qualidade propostos:

- `PENDING`: recebido, ainda não verificado.
- `VERIFIED`: confirmado por processo ou fonte autorizada.
- `REJECTED`: rejeitado pela moderação ou validação.
- `STALE`: ultrapassou a política de atualização aplicável.

A idade aceitável do dado será definida por categoria. Horário de funcionamento, preço e disponibilidade não terão uma validade universal.

## 6. Limites do MVP

O MVP prioriza:

1. Catálogo de municípios e categorias.
2. Cadastro e pesquisa geográfica de lugares.
3. Detalhes básicos e fonte dos registros.
4. Mobilidade e comparação de estacionamentos reaproveitados do projeto atual.
5. Observações de preço para categorias-piloto, com proveniência.
6. Aplicação web responsiva.

Comparação ampla de supermercado, reservas, disponibilidade em tempo real, recomendações por IA e publicação nas lojas ficam para fases posteriores, após fontes e regras de negócio verificadas.

## 7. Critérios de aceite do MVP

- Pesquisar municípios por nome e UF sem misturar cidades homônimas.
- Pesquisar lugares por categoria e raio, respeitando o município selecionado.
- Validar coordenadas e rejeitar valores fora dos limites geográficos.
- Mostrar fonte e data de atualização dos dados apresentados.
- Não misturar preços de unidades ou moedas diferentes.
- Preservar os resultados e regras do comparador de estacionamento legado.
- Executar testes antigos e novos na CI.
- Documentar limites de cobertura e ausência de dados sem fabricar resultados.
