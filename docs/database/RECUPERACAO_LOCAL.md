# Recuperação local de catálogo PostGIS

Esta receita não é um serviço de backup gerenciado. O CI ensaia a
recuperação lógica de **dados fictícios** no mesmo servidor PostGIS,
em outro banco vazio; compara contagens e impressões de todas as onze
tabelas da aplicação, além de permissões do leitor. Não envia artefatos
nem sobrescreve o banco de origem.

Antes de operar um catálogo local:

1. Interrompa novos cadastros e registre a versão do código, das migrações,
   do PostgreSQL e do PostGIS. Use uma conta administradora autorizada
   apenas para manutenção. Configure autenticação local por arquivo
   `pgpass` protegido; não coloque credenciais em comandos ou relatórios.
2. Em uma pasta privada fora do repositório, produza um dump customizado
   com `pg_dump --format=custom --file=backup.dump NOME_ORIGEM`.
   Escolha um nome novo, nunca um arquivo anterior. Confira código de saída,
   tamanho e SHA-256; proteja o arquivo (inclui dados e coordenadas
   não publicados) com permissões restritas e armazenamento criptografado.
3. Valide em um banco **novo e vazio**, com versões compatíveis do servidor
   e extensões e papéis previamente provisionados no destino. Por exemplo,
   `createdb --template=template0 NOME_RESTAURACAO` seguido de
   `pg_restore --exit-on-error --single-transaction --dbname=NOME_RESTAURACAO backup.dump`.
   Não use `--clean`, não restaure sobre a origem, não execute dumps
   desconhecidos. Verifique o host e as identidades antes de executar.
4. Compare contagens e integridade, consultas de catálogo, proveniência,
   geometria, estados pendentes e permissões antes de apontar o leitor
   local ao banco recuperado. Mantenha o original intacto e confirme a
   restauração independentemente.

O ensaio do CI preserva papéis existentes no servidor descartável;
`pg_dump` de um banco não exporta automaticamente os papéis globais,
senhas ou a configuração do servidor. Recuperação em um servidor novo,
rotação, retenção, criptografia operacional, teste de interrupções e
RPO/RTO medidos continuam exigindo planejamento e validação. Os hashes
de comparação não são publicados nem constituem autenticação do backup;
não execute o SQL de fingerprint em catálogos grandes ou privados
como se fosse ferramenta de monitoramento.
