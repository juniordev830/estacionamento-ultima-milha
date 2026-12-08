# Paginação opcional do catálogo Cidade 360

O cliente pode escolher uma janela da mesma lista `CitySummary` em
`GET /api/v1/cities?limit=20&offset=0`, sem mudar o formato do resultado.

- Sem parâmetros, continua retornando o catálogo completo como array.
- `limit`: de 1 a 100. Ao informar só `offset`, usa limite 50.
  `offset`: de 0 a 100.000, contado em registros; se omitido, usa zero.
  O teto evita saltos arbitrariamente grandes no catálogo de municípios.
  Valores inválidos retornam 422 antes de abrir a conexão.
- A projeção e a ordem UF/nome (colação C)/UUID são as mesmas. A janela
  é selecionada em uma única consulta com valores vinculados. Uma página
  após o fim e um catálogo vazio retornam `[]` com HTTP 200.
- A ordem é determinística em dados iguais. Alterações no catálogo entre
  páginas podem deslocar registros; a API não oferece snapshot entre chamadas.
- O detalhe, o health e o erro de indisponibilidade não mudam.
