# Limites municipais simplificados — importação local

A [documentação oficial da API de Malhas v3](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3)
descreve malhas **simplificadas** e os parâmetros de qualidade e formato.
A fonte é distinta da [Malha Municipal Digital anual](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html),
que utiliza SIRGAS 2000 e tem documentação técnica própria. O endpoint
consultado não forneceu a edição anual de referência; a versão gravada é
API v3 e qualidade máxima, **não** um ano presumido.

O [manual de acesso a dados geoespaciais](https://www.ibge.gov.br/geociencias/informacoes-ambientais/geomorfologia/15826-manual-tecnico-em-geociencias.html?edicao=25622)
trata de atribuição para os dados utilizados naquele manual. Isso não é
uma licença específica da API de Malhas. Não foi confirmada autorização
de redistribuição comercial deste GeoJSON; mantenha a atribuição IBGE,
confira os termos aplicáveis e não publique a geometria sem autorização.
O download de teste não acompanha o repositório. A
[nota metodológica do IBGE](https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102152.pdf)
explica que a representação cartográfica não substitui a definição legal
das divisas. O filtro evita coordenadas evidentemente fora da malha
disponível; não serve como comprovação jurídica nem garante precisão junto
às bordas da geometria simplificada.

## Procedimento local

1. Aplique as migrações 0001–0005. Execute
   `infrastructure/database/import_boundary_role.sql` uma vez. Um DBA cria
   login restrito membro de `cidade360_boundary_importer`. Não use
   superusuário. Configure `CIDADE360_BOUNDARY_IMPORT_DSN` com host
   127.0.0.1, banco e usuário explícitos, sem versionar credenciais.
   O script também atualiza permissões do grupo de submissão de lugares
   já existente; o script novo de cadastro de lugares inclui a mesma concessão.
2. Comprove o código municipal existente, fonte e permissão de uso.
   Obtenha explicitamente o GeoJSON da API pública (exemplo Natal/RN,
   código 2408102; somente quando autorizado):
   [URL fonte](https://servicodados.ibge.gov.br/api/v3/malhas/municipios/2408102?formato=application/vnd.geo%2Bjson&qualidade=maxima).
   Registre o instante de coleta com fuso.
3. Valide localmente, sem rede:

```bash
PYTHONPATH=apps/api/src python -m cidade360.import_boundary --ibge-code 2408102 --validate < limite.geojson
```

   A validação sintática informa hash SHA-256 e total de vértices; não afirma
   validade topológica sem PostGIS. A entrada exige uma única feição
   FeatureCollection com `properties.codarea` correspondente ao código,
   Polygon ou MultiPolygon, anéis fechados, lon/lat bidimensionais finitos,
   envelope amplo do Brasil (-75 a -25, -35 a 6; não uma geofence em si),
   sem CRS alternativo, até 8 MB e 200 mil vértices. A conversão Polygon
   para MultiPolygon preserva os vértices; não simplifica, repara ou reprojeta.
4. Após revisar a origem, aplique explicitamente com hash e data:

```bash
PYTHONPATH=apps/api/src python -m cidade360.import_boundary --ibge-code 2408102 --apply --expected-sha256 HASH_CONFERIDO --retrieved-at INSTANTE_ISO_COM_FUSO < limite.geojson
```

   A transação local verifica município existente e UF coerente com o código,
   SRID 4326, validade e área positiva. Guarda provedor, código, versão API,
   coleta declarada, hash exato e importação. Repetição idêntica mantém o
   registro e a data original; conflito exige revisão manual. Não sobrescreve
   limites legados nem cria municípios, não atualiza fontes comerciais, não
   inventa fuso, coordenadas ou edição anual. O hash e código demonstram
   consistência, não autenticidade criptográfica do provedor: confirme o
   arquivo diretamente na origem. O operador SQL privilegiado é de confiança.
   Não há atualização automática ou rede no script.
5. Consulte `GET /api/v1/cities/{cityId}/boundary-provenance`:
   `UNKNOWN` (ausente), `LEGACY` (geometria existente sem proveniência
   nova), `IBGE_SIMPLIFIED` (snapshot importado). Não expõe vértices.
   O cadastro local de lugares prefere o limite legado, senão o snapshot;
   `ST_Covers` rejeita fora e aceita pontos na borda. Sem limite, o cadastro
   mantém indicação explícita de verificação municipal não efetuada.
   Não retrovalida lugares anteriores nem permite alterar a aprovação.

## Evidência de acesso local (24/12/2026)

O endpoint oficial retornou uma FeatureCollection para Natal (2408102),
com uma feição Polygon e 150 vértices. Coleta: 11:04:10 UTC;
3.269 bytes; SHA-256
`a425a55565e003acfc90e3c8e76cdf87f36a56222a93bcf59e80a896d6b39e3e`.
A versão anual não consta do resultado. A fonte do arquivo é o endpoint
acima, não a massa de testes. É um piloto em ambiente descartável,
não cobertura nacional, uma base distribuída ou autorização de uso comercial.

## Alternativa anual verificada (MMD 2023, RN)

Foi obtido diretamente do [FTP oficial do IBGE](https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2023/UFs/RN/RN_Municipios_2023.zip)
o arquivo `RN_Municipios_2023.zip` (848.682 bytes, SHA-256
`84e30c80f3d0638cc1cc4621e0096ed46f454f47f25b488057bd26f660c7dc46`).
O PDF incluído no ZIP corresponde byte a byte à [nota metodológica oficial
01/2024](https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102152.pdf)
(SHA-256 `544fcb146c859b403a8e5e9bb10a9bdbdab0fada20437c30e356a34453654aec`).
Na p. 8 impressa, o IBGE informa licença compatível com CC BY 4.0 para a
MMD e derivados, inclusive uso comercial com atribuição. Preserve os
créditos, indique transformações e as limitações cartográficas descritas
na nota; isso não estende a comprovação à API simplificada v3.

O Shapefile de RN contém 167 feições, CRS SIRGAS 2000 (EPSG:4674).
Em área descartável, usando GDAL 3.10.3 e o código municipal 2408102, foi
extraído Natal em GeoJSON RFC 7946 com reprojeção explícita para EPSG:4326:

```bash
ogr2ogr -f GeoJSON -where "CD_MUN = '2408102'" -t_srs EPSG:4326 \
  -lco RFC7946=YES natal-mmd-2023.geojson RN_Municipios_2023.shp
```

Resultado: uma feição Polygon, 1.293 vértices, 37.674 bytes,
SHA-256 `587148d22ed44cda42b4c36c0c76e835ba3b826e847ced046122c5e1603101bc`.
O hash identifica esta transformação exata; não promete igualdade entre
versões do GDAL. Crédito sugerido: IBGE, Malha Municipal Digital 2023,
Rio Grande do Norte; recorte Natal e transformação EPSG:4674 para
EPSG:4326, CC BY 4.0 compatível, fonte e nota metodológica acima.

**Não use** o importador existente para registrar esse recorte anual como
`IBGE_SIMPLIFIED`: ele aceita exclusivamente a origem da API v3 e sua
proveniência seria falsa. A integração anual requer contrato separado
de origem, versão da edição, hash do ZIP original e hash da geometria
transformada, além de verificação topológica em PostGIS e política de
substituição. Nenhum dado obtido foi versionado, publicado ou inserido no
catálogo ativo.


### Validador anual independente (somente RN 2023)

Instale as dependências da API e disponibilize o GDAL com o comando
`ogr2ogr` no PATH. Execute sem DSN e sem acesso à rede:

```bash
PYTHONPATH=apps/api/src python -m cidade360.validate_annual_boundary \
  --ibge-code 2408102 < RN_Municipios_2023.zip
```

A entrada é limitada ao tamanho exato e SHA-256 do ZIP já conferido acima.
O programa não recebe argumentos arbitrários do GDAL: extrai apenas os
cinco componentes necessários do Shapefile em diretório temporário,
filtra pelo código RN informado e reprojeta explicitamente de EPSG:4674
para EPSG:4326, sem simplificação. A validação exige uma feição e a
propriedade anual `CD_MUN` correspondente ao código, além das restrições
de geometria do importador simplificado. O campo `codarea` da API v3
continua separado.

A saída JSON inclui `source_kind=IBGE_MMD_ANNUAL`, edição 2023, UF RN,
URLs oficiais, SHA-256 do ZIP e do GeoJSON gerado, versão do GDAL,
transformação, créditos e tamanho/quantidade de vértices. Não emite
a geometria nem salva registros por padrão; `stored=false` e
`postgis_validated=false` expressam esses limites. O resultado identifica
a transformação realizada, não autentica criptograficamente o provedor.
Um ZIP de outra edição, município ausente ou falha do GDAL produz código
2 sem relatório; esse piloto não aceita arquivos anuais de outros estados.

A migration 0007 cria `annual_municipal_boundaries`, separada do limite
ativo. A edição RN 2023 e o hash do ZIP são fixados no esquema; o
hash do recorte, a versão GDAL e o horário de inserção são registrados.
A origem, CRS e atribuição são definidos pelo contrato acima para esta
edição. O operador local revisa o relatório antes de aplicar; use um banco
local de teste previamente migrado e a role sem privilégios de alteração
definida em `infrastructure/database/import_annual_boundary_role.sql`.
Com o DSN local dessa identidade no ambiente
`CIDADE360_ANNUAL_BOUNDARY_IMPORT_DSN`, repita o comando acima com
`--apply --expected-payload-sha256 <hash-do-relatorio>`.
O PostGIS rejeita geometrias vazias, inválidas ou de área zero; a transação
serializável insere a edição uma vez, retorna inserted=0 para proveniência
idêntica e rejeita conflito. Nenhuma alteração no limite legado ou
simplificado, no geofence ou nas consultas públicas. A eleição de um
limite anual como ativo continua pendente de revisão explícita. Nenhum ZIP ou recorte oficial
acompanha a distribuição do código. A integração PostGIS usa apenas
geometrias fictícias e verifica topologia, conflito e privilégios; não
constitui importação dos dados municipais reais. O teste também mantém a edição
anual de um município sem limite ativo: sua proveniência pública permanece
UNKNOWN e uma submissão não recebe confirmação geográfica. Um ponto coberto
somente pela geometria anual, mas fora do limite legado, é recusado pelo
geofence legado. A suíte automatizada usa archive e
geometria fictícios, com a execução do GDAL simulada; a validação real
local com GDAL 3.10.3 e o ZIP conferido reproduziu o hash e os 1.293 vértices
de Natal acima.
