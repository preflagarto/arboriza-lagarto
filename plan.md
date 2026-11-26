# Plano de migração do Arboriza Lagarto para Django

O objetivo é evoluir o gerador local de fichas em Flask para um sistema municipal com inventário georreferenciado, consulta pública, participação cidadã e gestão técnica. Os dados botânicos, as fotografias, os endereços públicos existentes e as exportações HTML para uso offline devem sobreviver à migração. O comportamento esperado está em [requisitos.md](requisitos.md) e as entidades e restrições estão em [modelagem.md](modelagem.md).

## 1. Preparar a aplicação Django

- Adotar Django com templates renderizados no servidor e PostgreSQL como banco de destino. Organizar o sistema por domínio e implementar as relações e restrições das 17 entidades da modelagem.
- Definir o modelo de usuário e configurar `AUTH_USER_MODEL` antes da primeira migração. Cada usuário terá exatamente uma especialização, cidadão ou servidor. Aplicar as permissões de Público, Técnico e Administrador no servidor, inclusive nas consultas a anexos e nas exportações.
- Usar os modelos de usuário, cidadão, servidor e token de recuperação para identidade. Espécie, bairro e categoria de denúncia formam os catálogos auxiliares. Árvore, foto de árvore, intervenção e foto de intervenção compõem o inventário. Comentário, denúncia, tramitação, foto de denúncia e notificação sustentam a participação cidadã. O log de auditoria registra as operações críticas.
- Implementar auditoria desde a primeira operação administrativa. Gravar a alteração e seu log na mesma transação, identificando autor, data, hora e alteração. Conceder à conta da aplicação apenas leitura e inserção na tabela de logs.

## 2. Migrar o catálogo existente

O SQLite atual contém textos botânicos e fotos de árvore, fruto e folha. O esquema carece de coordenadas, bairro, estado fitossanitário e servidor responsável. Antes de emitir um código municipal ou uma placa, a equipe técnica precisa confirmar se a ficha descreve um exemplar físico ou uma espécie.

| Etapa | Entrega e verificação |
|---|---|
| Inventário | Trabalhar com cópia de `instance/arvores.db` e `instance/uploads/`. Identificar fichas por ID de origem e inventariar campos ausentes, possíveis duplicidades, caminhos de mídia e arquivos faltantes. |
| Importação | Criar comando de gerenciamento Django com simulação e reexecução por ID de origem. Conservar textos botânicos, datas, identificadores e fotografias com seus tipos. Executar duas vezes sobre a mesma origem e conferir que o número de fichas e mídias permanece estável. |
| Revisão técnica | Manter os dados incompletos em área de revisão. Um servidor confirma espécie e exemplar, informa localização e estado observado e verifica a fotografia. Registrar a autoria da revisão separadamente da proveniência do legado. |
| Publicação | Gerar código e URL estáveis para o exemplar validado. Manter os endereços legados acessíveis e redirecioná-los quando houver correspondência confirmada. Preservar a ficha HTML individual, o catálogo index.html e o ZIP com imagens incorporadas e links relativos. Verificar a navegação offline após descompactar o pacote. |

## 3. Implementar as entregas e verificar a cobertura funcional

A ordem abaixo segue as dependências entre contas, inventário, participação e relatórios. Cada linha associa regras e requisitos à verificação que encerra a entrega.

| Entrega | Regras e requisitos | Implementação e aceite |
|---|---|---|
| Contas e administração | RN04–RN05, RN09–RN11, RN16. RF02, RF19–RF25, RF40–RF45 | Implementar cadastro com validação de CPF, autenticação por e-mail, recuperação por token de uso único, edição de telefone e senha e proteção de CPF e e-mail contra alterações sem validação. Criptografar dados pessoais e usar índices de busca protegidos para garantir um único CPF e e-mail ativos, inclusive em reativações simultâneas. Testar acesso por URL com visitante, cidadão, técnico, administrador e conta desativada. Restringir a gestão de servidores e parâmetros ao administrador. |
| Inventário e intervenções | RN06–RN09, RN17, RN19. RF01, RF03–RF11 | Cadastrar e editar árvores com espécie, porte, estado, endereço, bairro, coordenadas WGS 84 com seis casas decimais e ao menos uma foto ativa. Garantir código único e unicidade das coordenadas no banco sob concorrência. Registrar intervenções com data, parecer e fotos opcionais. Bloquear exclusão física e registrar supressão no histórico. Gerar QR Code em SVG e PNG de alta resolução. Confirmar que a placa continua abrindo a ficha após edição ou supressão. |
| Consulta pública | RN01, RN06, RN18–RN19. RF12–RF18 | Entregar lista paginada com busca por código, nomes e endereço, filtros por bairro, espécie e estado e mapa agrupado com marcadores por estado. Cada cartão mostra foto principal, espécie, estado e link para a ficha. A ficha reúne dados botânicos, mapa, galeria, intervenções, comentários e contador. Conferir o mesmo exemplar por lista, mapa e leitura do QR Code, sem login. |
| Comentários e moderação | RN02, RN10, RN15–RN16. RF26–RF30 | Permitir publicação autenticada e edição ou exclusão pelo autor. Exibir nome, data/hora e texto. Testar tentativa de editar comentário alheio e verificar que a ocultação por administrador exige motivo, preserva o registro e remove a publicação da ficha. |
| Denúncias | RN03, RN12–RN14, RN16. RF31–RF39 | Aceitar denúncia vinculada a uma árvore ou a um ponto no mapa, com categoria, descrição, fotos opcionais e protocolo único. Disponibilizar fila técnica filtrada por estado, bairro, data ou árvore, com anexos, vistoria e parecer. Testar abertura, análise, vistoria e encerramento como concluída ou improcedente. Verificar que cada cidadão acompanha apenas suas denúncias e recebe atualização no painel e por e-mail a cada mudança de estado ou parecer. Permitir reenvio de e-mail após falha sem duplicar a tramitação. |
| Gestão e transparência | RN09–RN10, RN16, RN20. RF46–RF50 | Disponibilizar consulta administrativa dos logs por usuário, ação e período. Entregar ao técnico e ao administrador indicadores de árvores por bairro e estado, denúncias por estado e árvores mais acessadas, com exportação filtrada em CSV UTF-8 e PDF. Oferecer estatísticas públicas por bairro, espécies predominantes e taxa de resolução. Conferir os totais com uma base de resultados conhecidos e verificar o sigilo dos dados pessoais. |

## 4. Homologar os requisitos não funcionais

| Requisitos | Verificação para aceite |
|---|---|
| RNF01–RNF04 | Validar HTTPS com TLS 1.2 ou superior, senhas com Argon2id e salt, criptografia dos dados pessoais e autorização por perfil e por proprietário. Verificar proteção CSRF, escape de conteúdo público e parametrização de consultas. Conferir ausência de CPF, e-mail e telefone em respostas e arquivos públicos. |
| RNF05–RNF08 | Medir catálogo, transparência e ficha acessada por QR Code em conexão 4G, com limite de dois segundos. Navegar no mapa com 10.000 árvores agrupadas. Testar fotos de até 5 MB por imagem, redimensionamento e conversão para WebP. Usar cache com deduplicação por sessão/IP e consolidação assíncrona do contador. Conferir o total após acessos distintos e recarregamentos sucessivos. |
| RNF09–RNF12 | Validar telas em celular, tablet e desktop, navegação por teclado, contraste e textos alternativos conforme WCAG 2.1 AA e eMAG. Completar cadastro de cidadão e abertura de denúncia em até três etapas cada, com validação dos campos. Testar cadastro de árvore e denúncia com GPS autorizado e com seleção manual quando o acesso ao GPS for recusado. |
| RNF13–RNF16 | Monitorar mensalmente a disponibilidade de 99,5% da área pública e dos destinos de QR Codes. Automatizar backups incrementais diários e completos semanais de banco e mídias, com réplica externa e retenção mínima de 30 dias. Ensaiar restauração com RPO de até 24 horas e RTO de até quatro horas. Testar imutabilidade dos logs e configurar retenção mínima de cinco anos. |
| RNF17–RNF20 | Homologar as duas últimas versões estáveis de Chrome, Firefox, Safari e Edge nas plataformas aplicáveis. Verificar intercâmbio GeoJSON em WGS 84 com pontos conhecidos, CSV UTF-8, PDF e leitura dos QR Codes SVG e PNG após impressão. Documentar configuração, migrações e operação. Automatizar regressões de CPF, coordenadas, permissões, ciclo de denúncias e exportações legadas. |

## 5. Fazer a virada para produção

1. Ensaiar a migração em homologação e reconciliar o total de fichas de origem com as importadas e as pendentes. Conferir vínculos das fotos, nomes dos arquivos exportados e endereços antigos.
2. Suspender edições no Flask, fazer a cópia final do banco e dos uploads e executar a importação no Django. Manter a instalação de origem preservada durante a conferência.
3. Antes de liberar gravações no Django, verificar login por perfil, uma ficha por QR Code, downloads individuais e em lote, acesso ao mapa e envio de notificações. Se a conferência falhar, reabrir a instalação de origem e corrigir a importação antes de repetir a virada.
4. Liberar a aplicação após a reconciliação, registrar eventuais fichas ainda em revisão e acompanhar disponibilidade, erros de envio de e-mail e execução dos backups.
