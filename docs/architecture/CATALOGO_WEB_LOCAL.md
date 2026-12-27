# Catálogo web local

## Uso

Siga a preparação do README e provisione o banco local com os registros que
o operador esteja autorizado a usar; o projeto não inclui uma base urbana
real, não tenta inferir dados e não faz chamadas a serviços externos.
Com ambiente virtual preparado e `CIDADE360_DATABASE_DSN` definido para a
identidade leitora mínima, inicie:

```bash
PYTHONPATH=apps/api/src python -m uvicorn cidade360.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Abra `http://127.0.0.1:8000/`. Escolha município, busque por nome, UF
ou IBGE, filtre lugares por categoria e texto, abra detalhe e selecione
produto pela combinação chave/moeda/unidade no modo legado. A chave observada por si só não comprova equivalência semântica entre fontes. A comparação mostra uma
observação elegível por lugar; o histórico do lugar selecionado conserva
observações publicadas passadas, inclusive estimadas e desatualizadas
explicitamente identificadas. A moeda e o valor decimal são exibidos
sem conversão. Nenhum preço é inventado, garantido ou tratado como estoque.

### Comparação opt-in por produto mestre

Na seção 03, selecione **Produto mestre revisado** para listar definições
ativas de nome, variante e unidade. A listagem é geral, e não informa
disponibilidade local. Selecione a definição, confirme a moeda de três letras
ASCII maiúsculas (BRL por padrão) e pressione **Comparar no município**.
Somente equivalências aprovadas de fonte/chave/unidade e vigência participam
da comparação, com a mesma moeda. O resultado ainda mostra chaves originais
e proveniência. Não há conversão nem associação automática por nome.

Mudar moeda invalida e cancela a comparação anterior. Mudar modo, município
ou produto invalida também a seleção e resultados pertinentes; uma mudança
de município restaura o modo legado e a moeda BRL. O histórico individual
continua no modo legado: não é exibido um suposto histórico mestre. Catálogo
vazio e indisponibilidade são diferentes, e nenhum caso sugere preço real.
Os controles usam nomes visíveis, foco nativo, campos rotulados e mensagens
de estado; não dependem de cor ou ponteiro para operar.

O raio opcional só é consultado quando latitude, longitude e raio são
informados juntos pelo operador. Use referência pública aproximada; não
forneça coordenadas residenciais. Os valores são enviados na query HTTP da
API local, de modo que logs de acesso devem permanecer desabilitados
(configuração acima); não há solicitação de localização do dispositivo,
armazenamento de coordenadas no navegador, analytics ou chamadas externas.
O operador do servidor ainda pode observar as requisições; não há promessa
de privacidade absoluta.

Cada listagem usa páginas de até 12 resultados; categorias são carregadas
em blocos de até 100. Ao acionar o botão de mais categorias, o foco do teclado vai para o estado da consulta antes de desativar o botão; a última página anuncia o total de categorias únicas. Em caso de falha o botão volta a ficar disponível sem perder o deslocamento. Os filtros sobrevivem à paginação. Se uma página falhar, o botão **Tentar novamente** permite repetir somente essa consulta, mantendo filtros e deslocamento; ele não aparece ao receber uma página vazia ou válida. Uma nova pesquisa cancela a anterior e reinicia a página. Uma nova seleção
invalida detalhes e resultados de preço anteriores. Catálogo vazio,
indisponível e erros de entrada têm mensagens próprias. A interface
não oferece escrita, autenticação, administração, reservas ou rotas novas.

## Superfície e segurança

Somente três rotas de ativos estáticos (`/`, `/catalog/catalog.css`,
`/catalog/catalog.js`), sem listagem de arquivos nem caminho dinâmico.
CSP restringe scripts, estilos e conexões à mesma origem; não há HTML
dinâmico inseguro, código inline ou CDN. Políticas HTTP proíbem iframes,
geolocalização e envio de referrer. Valores de catálogo são renderizados
como texto, inclusive atribuição, licença e termos; não há navegação
automática para links de fontes. O servidor mantém a credencial de leitura
e os scripts não manipulam identidades SQL. A aplicação permanece local,
sem garantia de exposição segura à internet.

## Testes reproduzíveis

A suíte Python usual valida os ativos, cabeçalhos e regressões da API. A
suíte `apps/api/web_integration/catalog.browser.cjs` usa Chromium real em
desktop (1366×900) e celular emulado (390×844), com API HTTP e PostGIS
descartável provisionado por `cities_api_fixture.sql` e
`web_catalog_fixture.sql` (13 municípios fictícios adicionais para paginação). Ela exige ambiente
de teste com Node, `playwright-core` 1.62.1 e Chromium confiável; informe
o caminho do módulo e executável via `CIDADE360_PLAYWRIGHT_MODULE` e
`CIDADE360_CHROMIUM_PATH`. Não há dependência de navegador no runtime
da aplicação. Inicie a API com a base fictícia em 127.0.0.1:8765
(`CIDADE360_WEB_BASE`, se outra porta loopback for utilizada) e rode:

```bash
node apps/api/web_integration/catalog.browser.cjs
```

Para verificar a nova tentativa independentemente do PostGIS, o script
`apps/api/web_integration/pagination.browser.cjs` serve os ativos e respostas
fictícias por HTTP loopback, com falha temporária na segunda página. Use as
mesmas variáveis de Chromium/Playwright:

```bash
node apps/api/web_integration/pagination.browser.cjs
```

O teste verifica a segunda página recuperada sem alterar o deslocamento,
a ausência de resultados obsoletos, uma consulta vazia e ausência de
conexões externas, erros JavaScript ou overflow em duas dimensões.

O teste PostGIS verifica fluxos efetivos de filtros, paginação, IBGE e raio, detalhe de lugar,
comparação decimal, histórico, mudança de município sem dados obsoletos,
valores de resposta com markup tratados como texto, vazio, indisponibilidade,
ausência de requests externos, erros JavaScript e overflow horizontal
nessas duas dimensões. Os fixtures não representam cidades ou preços reais.
Teste não substitui auditoria completa de acessibilidade, aparelhos físicos,
navegadores alternativos ou teste de produção.

O detalhe de município pode mostrar a proveniência IBGE e instante de coleta
quando a migração 0002 e as permissões de leitura correspondentes estão
presentes. Para os registros antigos, informa que a origem não foi
registrada; se indisponível, não inventa origem.

Categorias hierárquicas usam o caminho de nomes (pai/subcategoria) quando
os ancestrais estiverem carregados; não misturam categorias com dados
comerciais. O catálogo público continua excluindo lugares e observações
associados a fontes inativas, mesmo que submetidos por operador local.


O terceiro cenário de navegador usa a massa fictícia de
`product_master_fixture.sql`, depois do teste de integração de submissão,
revisão e revogação. `product_master_web_fixture.sql` reativa exclusivamente
essa definição e seu vínculo fictício e acrescenta um candidato pendente.
Com API local e fixtures descartáveis, execute:

```bash
node apps/api/web_integration/catalog.browser.cjs --master-catalog
```

O cenário testa seleção acessível, variante, valores em BRL e USD separados,
ausência de vínculo e observação expirada, moeda inválida, retorno vazio,
HTTP 503, cancelamento de resposta anterior, mudança de modo, troca de
município, legado preservado, sem overflow/requests externos/erros JS em
desktop e tamanho de celular.
