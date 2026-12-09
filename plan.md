# Plano de migração do Arboriza Lagarto para Django

Migrar o catálogo da SEMDU de Flask e SQLite para Django e PostgreSQL. Ao final, a população poderá localizar árvores e acompanhar denúncias, e a equipe municipal poderá registrar intervenções e consultar o histórico de cada exemplar. A migração deve preservar dados botânicos, fotos, endereços públicos e fichas HTML para uso offline.

As entregas abaixo seguem as regras de negócio, o modelo de dados e as diretrizes de desenvolvimento do repositório. [Requisitos](requisitos.md) · [Modelagem](modelagem.md) · [Diretrizes técnicas](AGENT.md)

## 1. Preparar a aplicação e o banco

- Configurar Python 3.12+, Django 5.2 LTS e PostgreSQL 16+. Manter as páginas públicas em templates Django. Para a API do mapa e as demais consultas HTTP que retornam dados, adotar uma das opções previstas no guia, Django REST Framework ou Django Ninja.
- Gerenciar dependências com `uv`. Separar `base.py`, `local.py`, `test.py` e `production.py` em `config/settings/`. Carregar a configuração por variáveis de ambiente. Configurar Redis para cache e Celery para tarefas como envio de e-mail e consolidação de acessos.
- Distribuir as 17 entidades entre identidade e acesso, catálogos auxiliares, inventário e intervenções, participação cidadã e auditoria. Definir `AUTH_USER_MODEL` antes da primeira migração e referenciá-lo por `settings.AUTH_USER_MODEL` ou `get_user_model()`. Cada conta terá um perfil de cidadão ou servidor, e os servidores terão papel técnico ou administrativo.
- Usar `BigAutoField` para chaves internas e UUID único e indexado nas rotas públicas da API. Manter o código municipal da árvore e o protocolo de denúncia como identificadores de negócio. Ao tornar um campo obrigatório em tabela existente, permitir nulos na primeira migração, preencher e conferir os dados e aplicar a restrição em uma nova migração. Preservar as migrações já integradas ou aplicadas.

## 2. Organizar a implementação por domínio

| Camada | Aplicação no Arboriza |
|---|---|
| Modelos (`models.py`) | Definir campos, relações, índices e restrições no banco. Garantir, por exemplo, a unicidade do código da árvore e do par de coordenadas. |
| Escrita (`services.py`) | Implementar serviços tipados com `@transaction.atomic`. Ao registrar uma intervenção ou tramitar uma denúncia, gravar a mudança e a auditoria na mesma transação, com autor e data. Acionar tarefas Celery por `transaction.on_commit()`. Fazer essas chamadas explicitamente no serviço. |
| Leitura (`selectors.py`) | Concentrar filtros do catálogo, fila de denúncias e indicadores em consultas tipadas pelo ORM. Na lista de árvores, carregar espécie e bairro com `select_related()` e coleções de fotos exibidas com `prefetch_related()`. |
| HTTP (`apis.py` ou `views.py`) | Declarar a permissão de cada rota, validar a entrada, chamar o serviço ou seletor e renderizar o template ou serializar a resposta. Documentar o acesso anônimo à consulta pública. Verificar perfil e titularidade também em anexos e exportações. |

Implementar a auditoria junto à primeira operação administrativa. Conceder à conta da aplicação apenas leitura e inserção na tabela de logs e testar que um erro durante a gravação do log também desfaz a mudança de negócio.

## 3. Migrar o catálogo existente

O SQLite atual contém textos botânicos e fotos de árvore, fruto e folha. O esquema carece de coordenadas, bairro, estado fitossanitário e servidor responsável. Antes de emitir um código municipal ou uma placa, a equipe técnica precisa confirmar se a ficha descreve um exemplar físico ou uma espécie.

| Etapa | Entrega e verificação |
|---|---|
| Inventário | Trabalhar com cópia de `instance/arvores.db` e `instance/uploads/`. Identificar fichas por ID de origem e inventariar campos ausentes, possíveis duplicidades, caminhos de mídia e arquivos faltantes. |
| Importação | Criar comando de gerenciamento Django com simulação e reexecução por ID de origem. Conservar textos botânicos, datas, identificadores e fotografias com seus tipos. Executar duas vezes sobre a mesma origem e conferir que o número de fichas e mídias permanece estável. |
| Revisão técnica | Manter os dados incompletos em área de revisão. Um servidor confirma espécie e exemplar, informa localização e estado observado e verifica a fotografia. Registrar a autoria da revisão separadamente da proveniência do legado. |
| Publicação | Gerar código e URL estáveis para o exemplar validado. Manter os endereços legados acessíveis e redirecioná-los quando houver correspondência confirmada. Preservar a ficha HTML individual, o catálogo index.html e o ZIP com imagens incorporadas e links relativos. Verificar a navegação offline após descompactar o pacote. |

## 4. Entregar e validar as funcionalidades

A ordem abaixo segue as dependências entre contas, inventário, participação e relatórios. Cada linha associa regras e requisitos à verificação que encerra a entrega.

| Entrega | Regras e requisitos | Implementação e aceite |
|---|---|---|
| Contas e administração | RN04–RN05, RN09–RN11, RN16. RF02, RF19–RF25, RF40–RF45 | Implementar cadastro com validação de CPF, autenticação por e-mail, recuperação por token de uso único, edição de telefone e senha e proteção de CPF e e-mail contra alterações sem validação. Criptografar dados pessoais e usar índices de busca protegidos para garantir um único CPF e e-mail ativos, inclusive em reativações simultâneas. Testar acesso por URL com visitante, cidadão, técnico, administrador e conta desativada. Restringir a gestão de servidores e parâmetros ao administrador. |
| Inventário e intervenções | RN06–RN09, RN17, RN19. RF01, RF03–RF11 | Cadastrar e editar árvores com espécie, porte, estado, endereço, bairro, coordenadas WGS 84 com seis casas decimais e ao menos uma foto ativa. Garantir código único e unicidade das coordenadas no banco sob concorrência. Registrar intervenções com data, parecer e fotos opcionais. Bloquear exclusão física e registrar supressão no histórico. Gerar QR Code em SVG e PNG de alta resolução. Confirmar que a placa continua abrindo a ficha após edição ou supressão. |
| Consulta pública | RN01, RN06, RN18–RN19. RF12–RF18 | Entregar lista paginada com busca por código, nomes e endereço, filtros por bairro, espécie e estado e mapa agrupado com marcadores por estado. Cada cartão mostra foto principal, espécie, estado e link para a ficha. A ficha reúne dados botânicos, mapa, galeria, intervenções, comentários e contador. Conferir o mesmo exemplar por lista, mapa e leitura do QR Code, sem login. |
| Comentários e moderação | RN02, RN10, RN15–RN16. RF26–RF30 | Permitir publicação autenticada e edição ou exclusão pelo autor. Exibir nome, data/hora e texto. Testar tentativa de editar comentário alheio e verificar que a ocultação por administrador exige motivo, preserva o registro e remove a publicação da ficha. |
| Denúncias | RN03, RN12–RN14, RN16. RF31–RF39 | Aceitar denúncia vinculada a uma árvore ou a um ponto no mapa, com categoria, descrição, fotos opcionais e protocolo único. Disponibilizar fila técnica filtrada por estado, bairro, data ou árvore, com anexos, vistoria e parecer. Testar abertura, análise, vistoria e encerramento como concluída ou improcedente. Verificar que cada cidadão acompanha apenas suas denúncias e recebe atualização no painel e por e-mail a cada mudança de estado ou parecer. Permitir reenvio de e-mail após falha sem duplicar a tramitação. |
| Gestão e transparência | RN09–RN10, RN16, RN20. RF46–RF50 | Disponibilizar consulta administrativa dos logs por usuário, ação e período. Entregar ao técnico e ao administrador indicadores de árvores por bairro e estado, denúncias por estado e árvores mais acessadas, com exportação filtrada em CSV UTF-8 e PDF. Oferecer estatísticas públicas por bairro, espécies predominantes e taxa de resolução. Conferir os totais com uma base de resultados conhecidos e verificar o sigilo dos dados pessoais. |

## 5. Testar as entregas e homologar o sistema

Para cada serviço, cobrir o fluxo de sucesso, as falhas de validação e, quando aplicável, a reversão da transação. Usar `pytest` com `pytest-django`, criar os dados com `factory_boy` em `tests/factories.py` e simular serviços externos com `pytest-mock` ou `responses`. No fluxo de denúncias, verificar que a tarefa de e-mail só é agendada após a confirmação da transação e que o reenvio mantém um único registro da tramitação.

A partir da criação do projeto Django, executar as verificações do guia a cada entrega. Configurar o `mypy` com `django-stubs`. Na verificação de implantação, usar as configurações de produção.

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy .
uv run python manage.py makemigrations --check --dry-run
uv run pytest -n auto
uv run python manage.py check --deploy
```

Além das verificações de código, homologar as metas de operação e de uso em campo.

| Requisitos | Verificação para aceite |
|---|---|
| RNF01–RNF04 | Validar HTTPS com TLS 1.2 ou superior, senhas com Argon2id e salt, criptografia dos dados pessoais e autorização por perfil e por proprietário. Verificar proteção CSRF, escape de conteúdo público e parametrização de consultas. Conferir ausência de CPF, e-mail e telefone em respostas e arquivos públicos. |
| RNF05–RNF08 | Medir catálogo, transparência e ficha acessada por QR Code em conexão 4G, com limite de dois segundos. Navegar no mapa com 10.000 árvores agrupadas. Testar fotos de até 5 MB por imagem, redimensionamento e conversão para WebP. Usar cache com deduplicação por sessão/IP e consolidação assíncrona do contador. Conferir o total após acessos distintos e recarregamentos sucessivos. |
| RNF09–RNF12 | Validar telas em celular, tablet e desktop, navegação por teclado, contraste e textos alternativos conforme WCAG 2.1 AA e eMAG. Completar cadastro de cidadão e abertura de denúncia em até três etapas cada, com validação dos campos. Testar cadastro de árvore e denúncia com GPS autorizado e com seleção manual quando o acesso ao GPS for recusado. |
| RNF13–RNF16 | Monitorar mensalmente a disponibilidade de 99,5% da área pública e dos destinos de QR Codes. Automatizar backups incrementais diários e completos semanais de banco e mídias, com réplica externa e retenção mínima de 30 dias. Ensaiar restauração com RPO de até 24 horas e RTO de até quatro horas. Testar imutabilidade dos logs e configurar retenção mínima de cinco anos. |
| RNF17–RNF20 | Homologar as duas últimas versões estáveis de Chrome, Firefox, Safari e Edge nas plataformas aplicáveis. Verificar intercâmbio GeoJSON em WGS 84 com pontos conhecidos, CSV UTF-8, PDF e leitura dos QR Codes SVG e PNG após impressão. Documentar configuração, migrações e operação. Automatizar regressões de CPF, coordenadas, permissões, ciclo de denúncias e exportações legadas. |

O [registro da homologação](operacao/README.md) reúne as medições por requisito, os comandos para repetir os ensaios e os itens que dependem de dispositivos físicos ou de histórico de produção.

## 6. Fazer a virada para produção

1. Ensaiar a migração em homologação e reconciliar o total de fichas de origem com as importadas e as pendentes. Conferir vínculos das fotos, nomes dos arquivos exportados e endereços antigos.
2. Suspender edições no Flask, fazer a cópia final do banco e dos uploads e executar a importação no Django. Manter a instalação de origem preservada durante a conferência.
3. Antes de liberar gravações no Django, verificar login por perfil, uma ficha por QR Code, downloads individuais e em lote, acesso ao mapa e envio de notificações. Se a conferência falhar, reabrir a instalação de origem e corrigir a importação antes de repetir a virada.
4. Liberar a aplicação após a reconciliação, registrar eventuais fichas ainda em revisão e acompanhar disponibilidade, erros de envio de e-mail e execução dos backups.

## 7. Integrar o sistema ao Docker

Usar Docker Compose para que a equipe consiga subir o inventário a partir de um checkout limpo. Preparar o ambiente durante o desenvolvimento e validá-lo em homologação antes da virada da etapa 6.

| Entrega | Implementação e aceite |
|---|---|
| Imagem da aplicação | Criar um `Dockerfile` com Python 3.12+ e instalar as dependências com `uv` e `uv.lock`. Usar a mesma imagem para Django e Celery, com processos executados por usuário sem privilégios. Incluir templates e imagens institucionais. Excluir do contexto de build, via `.dockerignore`, credenciais, `instance/`, `.git/` e `.venv/`. |
| Serviços e rede | Definir `web`, `worker`, `db` (PostgreSQL 16+) e `redis` em `compose.yaml`. Configurar `DATABASE_URL`, `REDIS_URL` e `CELERY_BROKER_URL` com os nomes dos serviços na rede interna. Aguardar a prontidão do PostgreSQL e do Redis. Em desenvolvimento, expor o portal em `127.0.0.1:8000` e iniciar o worker com `celery -A config worker`. |
| Banco, arquivos e legado | Usar volumes persistentes para o PostgreSQL e para os anexos privados em `ARBORIZA_ANEXOS_DIR`. Montar a cópia do catálogo Flask em `/legado` como somente leitura. Executar `python manage.py importar_catalogo /legado --simular` e importar duas vezes o mesmo conteúdo para conferir as contagens de fichas e fotos. |
| Implantação | Executar as migrações uma vez por versão com o papel proprietário, verificar as permissões com `configurar_auditoria` e iniciar web e worker com o papel da aplicação. Em homologação e produção, usar `config.settings.production`, servir `config.wsgi:application` com um servidor WSGI atrás de HTTPS e disponibilizar os estáticos de `collectstatic`. Fornecer chaves Django, chaves dos dados pessoais e credenciais por ambiente em tempo de execução. |
| Documentação | Acrescentar ao README os comandos para construir as imagens, iniciar os serviços, migrar o banco, executar os testes, consultar logs e parar os contêineres preservando os volumes. |

**Verificação de ponta a ponta.** Em um ambiente descartável, validar o arquivo com `docker compose config --quiet` e construir as imagens. Abrir o catálogo, tramitar uma denúncia e conferir a entrega da notificação pelo worker em uma caixa de e-mail de teste. Recriar os contêineres usando os mesmos volumes e confirmar que a ficha da árvore e o anexo da denúncia continuam acessíveis a quem tem permissão. Por fim, baixar o ZIP do catálogo importado e abrir `index.html` offline.

## 8. Construir e distribuir o pacote de contêiner pelo GitHub Actions

Distribuir o Arboriza como pacote OCI em `ghcr.io/preflagarto/arboriza-lagarto`. O Dockerfile instala as dependências travadas com `uv.lock` e copia o código, os templates e os estáticos. O projeto ainda não declara um backend de empacotamento Python. Se houver necessidade de distribuir wheel e sdist separadamente, definir primeiro o backend e o conteúdo desses artefatos, incluindo os recursos Django, e testar a instalação em um ambiente limpo com `uv build`. [Empacotamento Python com uv](https://docs.astral.sh/uv/guides/package/)

### Gatilhos e permissões

| Evento | Resultado |
|---|---|
| Pull request para `main` | Executar as verificações e construir e testar a imagem. O workflow usa `contents: read`, inclusive para contribuições de forks. |
| Push em `main` | Revalidar o commit integrado e, após sucesso, publicar a tag `sha-<SHA completo>`. |
| Push de tag de versão `vMAJOR.MINOR.PATCH` | Validar o formato da tag e confirmar que o commit pertence ao histórico de `main`. Promover o digest já publicado como `sha-<SHA completo>` para a tag de versão. Se a publicação do commit ainda estiver em andamento, reexecutar o release quando ela terminar. |

Proteger `main` com as verificações do CI e restringir a criação e alteração das tags de versão a quem mantém os releases. Usar `GITHUB_TOKEN` com `packages: write` apenas no job de publicação. Autorizar `packages: read` apenas nas execuções confiáveis que consultam ou testam uma imagem existente. Fixar as actions externas por SHA completo. Preencher os rótulos OCI `org.opencontainers.image.source` e `org.opencontainers.image.revision`. Conferir o vínculo com o repositório e o acesso em **Manage Actions access** caso o pacote já exista. Manter a visibilidade privada na configuração inicial. [Publicação pelo GitHub Actions](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images) · [Controle de acesso do pacote](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility)

### Jobs propostos

1. **Verificar o código.** Usar Linux, Python 3.13 e a mesma versão de `uv` do Dockerfile. Executar `uv sync --locked`, Ruff (lint e formatação), mypy, `makemigrations --check --dry-run` e `pytest -n auto --maxprocesses=4`. Disponibilizar PostgreSQL 16 com healthcheck e uma conta de teste com permissão `CREATEDB` em `TEST_DATABASE_URL`. O perfil de teste usa cache e e-mail em memória e Celery síncrono. Instalar `zbar-tools` e `poppler-utils` no runner para que a suíte também confira QR e PDF. Usar chaves descartáveis para `manage.py check --deploy --settings=config.settings.production --fail-level WARNING`. O cache de dependências deve considerar o `uv.lock`. [uv no GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)
2. **Construir e testar a imagem.** Usar Buildx, o alvo `production` do Dockerfile e, inicialmente, `linux/amd64`. Confirmar a arquitetura do host de produção antes do primeiro release. Em PRs e em commits de `main` sem imagem publicada, carregar a imagem recém-construída no runner. Em releases e reexecuções com imagem já publicada, baixar o digest do commit e conferir o rótulo de revisão. Testar a imagem selecionada com um projeto Compose descartável, usando PostgreSQL 16, Redis 7 e configurações de produção fictícias. Confirmar que `migrate` termina com código zero, que as permissões de auditoria estão corretas, que `collectstatic` gera os estáticos e que o Gunicorn responde em `/` e o worker atende a uma sondagem Celery. Usar o mesmo ID de imagem nos serviços. Em caso de falha, anexar os logs antes de remover o projeto e seus volumes descartáveis. Para cada imagem nova, usar `docker save` para entregar o mesmo artefato ao teste de integridade e, em pushes autorizados, à publicação.
3. **Publicar a imagem aprovada.** Depender da conclusão dos dois jobs anteriores e serializar a publicação por commit. Para uma imagem nova, baixar o artefato da mesma execução, importar com `docker load`, autenticar no GHCR e publicar sem recompilar. Para uma versão, associar a tag ao manifesto do digest testado e conferir que as duas tags resolvem para o mesmo digest. Tratar uma tag existente com o mesmo digest como reexecução bem-sucedida e recusar a troca de um digest já associado à tag. Registrar no resumo da execução as tags e a referência completa `ghcr.io/preflagarto/arboriza-lagarto@sha256:<digest>` retornada pelo registro.

O [workflow de build](.github/workflows/build.yaml) entrega a imagem ao [teste de integridade](.github/workflows/integridade.yaml) e aguarda sua aprovação para publicar. As correções de formatação do teste e da tipagem de `gravar_parametro` passaram nas verificações do Ruff e do mypy.

### Consumo pelo Docker Compose e aceite

O Compose de produção ainda herda `build` para `web` e `pull_policy: never` para a aplicação. Na implementação, adicionar uma configuração de distribuição que remova `build` de `web` e defina `pull_policy: missing` para `web`, `worker`, `migrate` e o serviço opcional `importador`. Usar o mesmo `ARBORIZA_IMAGE` por digest nos quatro serviços e manter o fluxo de build local para desenvolvimento. Validar a configuração efetiva com `docker compose config` e baixar a imagem antes de executar `up -d --no-build`. Para o pacote privado, autenticar o host com uma credencial que tenha `read:packages`. [Composição de arquivos Docker Compose](https://docs.docker.com/reference/compose-file/merge/) · [Autenticação no GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)

O aceite exige um PR verde sem publicação, um push autorizado que produza uma referência baixável por digest e um ensaio de homologação que inicie a aplicação com essa referência. Registrar o digest anterior e a revisão da configuração de operação antes da atualização. Para voltar à imagem anterior, conferir a compatibilidade das migrações aplicadas com aquela versão e usar o roteiro de restauração quando a reversão exigir recuperar dados. A publicação no registro termina no GitHub Actions. A implantação permanece sob controle da operação.
