# Tratamento de endereços e rotas

Esta ferramenta lê um JSON fornecido pelo operador, calcula em memória e escreve um relatório no terminal. Não coleta GPS do dispositivo, não mantém banco de histórico e não executa um serviço autenticado. Não há retenção persistente interna: os dados deixam o processo ao encerrar a execução. Isso não apaga o arquivo de entrada nem um relatório redirecionado pelo operador.

Entradas, CSVs, relatórios e links Google Maps podem identificar residência, trabalho e deslocamentos. Use dados fictícios nos exemplos e mantenha arquivos reais em `private-data/` e exports em `exports/`, que não devem ser versionados. Proteja diretórios com acesso exclusivo e criptografia do dispositivo; evite terminais/logs de CI públicos. Não passe endereços sensíveis em argumentos do shell nem publique URLs completas. O stdout é o relatório solicitado, não um log público.

Conserve arquivos de uma operação somente até concluir a finalidade; propõe-se excluir ao fim do turno ou, quando necessária reconciliação, em até 7 dias. A implantação ou operador precisa executar essa expiração também em backups e exports. O programa não controla arquivos externos nem oferece garantia de apagamento físico em SSDs ou cópias. Não há base técnica para adicionar banco, autenticação ou criptografia própria a um CLI que não persiste dados.

Abrir um link de rota transmite os endereços ao Google. O projeto `transito-google-routes-rn` também envia origem/destino à API quando `fonte=google`; a chave deve ficar em variável de ambiente, com restrições e quotas adequadas. Demais cálculos locais não precisam dessa chave. Revise finalidade, compartilhamento e fundamento aplicável antes de usar dados pessoais. Esta política técnica não certifica conformidade legal.
