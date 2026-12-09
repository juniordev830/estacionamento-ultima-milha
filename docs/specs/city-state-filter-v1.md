# Filtrar por UF antes da paginação

- `GET /api/v1/cities?state_code=RN` lista só cidades da UF informada,
  usando as siglas oficiais aceitas no catálogo, sem distinguir caixa.
- O filtro é opcional. Vazio, espaços, siglas desconhecidas e o texto
  `null` são inválidos (422). Omitir a opção não filtra.
- O filtro antecede `limit`/`offset`; os mesmos limites, ordenação e
  formato de array permanecem. Só a UF, sem paginação, lista toda a UF.
- UF válida sem registros retorna array vazio; dependência indisponível
  mantém 503. Não se consultam posições, dados pessoais ou outras tabelas.
