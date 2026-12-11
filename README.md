# Arboriza Lagarto

O Arboriza Lagarto é o inventário de árvores da SEMDU de Lagarto (SE). No portal Django, a população consulta os exemplares catalogados, com espécie, bairro, estado fitossanitário e fotos. A equipe municipal revisa fichas históricas, registra intervenções e acompanha denúncias ambientais.

| Para | Onde acessar no Django |
|---|---|
| Consultar o inventário municipal | `/` para a lista e `/arvores/<uuid>/` para a página de um exemplar |
| Localizar árvores no mapa | `/mapa/` com busca, filtros e marcadores por estado fitossanitário |
| Consultar os indicadores públicos | `/transparencia/` |
| Criar conta, recuperar senha e acompanhar denúncias | `/conta/cadastrar/`, `/conta/recuperar/` e `/conta/` |
| Cadastrar árvores e analisar denúncias | `/gestao/` para a equipe municipal |
| Consultar o acervo histórico importado | `/catalogo` para a lista e `/catalogo/arvore/<id_origem>` para a ficha |
| Revisar fichas como técnico ou administrador | `/revisao/legado/` |
| Levar o acervo histórico para uso offline | `/baixar-todos-html` |

Uma ficha histórica pode descrever uma espécie inteira. Ela ganha um código municipal e uma página de exemplar quando um servidor confirma a árvore em campo. A instalação original em Flask continua disponível para editar o acervo SQLite e gerar as exportações existentes.

## Iniciar com Docker Compose

O Docker com o plugin Compose é suficiente para iniciar o portal. Na primeira instalação de desenvolvimento, copie o modelo para `.env` na raiz do repositório. Os valores iniciais usam PostgreSQL, Redis e Mailpit do próprio Compose.

```bash
cp -n .env.example .env
```

Para construir e iniciar os serviços, execute os comandos na mesma pasta.

```bash
docker compose config --quiet
docker compose build web
docker compose up -d
docker compose ps -a
```

Abra o [portal local](http://127.0.0.1:8000/) e a [caixa de e-mail de teste do Mailpit](http://127.0.0.1:8025/). O inventário começa vazio. O Django e o worker Celery usam a mesma imagem. O serviço `migrate` prepara o banco, configura e verifica as permissões de auditoria e coleta os arquivos estáticos. A saída `Exited (0)` desse serviço indica sucesso. O portal e o worker aguardam essa conclusão e a prontidão do PostgreSQL e do Redis.

O Compose lê `.env` e `compose.override.yaml` automaticamente no desenvolvimento. Para trocar as portas locais, edite `ARBORIZA_PORTA` (portal) e `ARBORIZA_PORTA_EMAIL` (Mailpit) em `.env` e execute `docker compose up -d` novamente. Variáveis já exportadas no terminal têm precedência. O Compose entrega a cada serviço as variáveis declaradas para ele. Os arquivos com credenciais ficam fora do Git e da imagem.

Para executar comandos Django neste ambiente, use `docker compose exec web python manage.py`. Use o serviço `migrate` para aplicar migrações com o papel proprietário.

| Operação em desenvolvimento | Comando |
|---|---|
| Aplicar migrações e conferir as permissões após atualizar o código | `docker compose run --rm migrate` |
| Executar a suíte em bancos de teste separados | `docker compose run --rm testes` |
| Ler o resultado da preparação do banco | `docker compose logs migrate` |
| Acompanhar o portal e o processamento das notificações | `docker compose logs -f web worker` |
| Parar e remover os contêineres, preservando os volumes | `docker compose down` |

Para retomar, execute `docker compose up -d` com o mesmo nome de projeto. O PostgreSQL guarda as fichas e as fotos novas no volume `postgres`. O volume `anexos`, montado em `/dados/anexos`, guarda anexos privados anteriores à etapa 4.

### Importar uma cópia do catálogo Flask com Docker

Com o ambiente em execução, aponte `ARBORIZA_LEGADO_DIR` para a pasta que contém `arvores.db` e `uploads/`. O importador monta a cópia em `/legado` como somente leitura. Em uma base de teste nova, simule a operação e importe a mesma cópia duas vezes para conferir o resultado.

```bash
export ARBORIZA_LEGADO_DIR=/caminho/da/copia
docker compose run --rm --no-deps importador --simular
docker compose run --rm --no-deps importador
docker compose run --rm --no-deps importador
```

A segunda importação deve classificar as mesmas fichas como `inalterada`. Consulte o acervo em `/catalogo`. Para conferir a exportação offline, baixe `/baixar-todos-html`, descompacte o ZIP e abra `index.html`.

### Homologação e produção com HTTPS

Configure o DNS do domínio para o servidor e disponibilize as portas TCP 80 e 443 ao Caddy. Na primeira instalação, crie o arquivo de produção e preencha os campos obrigatórios antes de iniciar os serviços.

```bash
(umask 077 && cp -n .env.production.example .env.production)
```

| Variáveis | Uso |
|---|---|
| `ARBORIZA_DOMINIO` | Nome público do portal, por exemplo `arboriza.exemplo.org`. Define o host permitido, a origem HTTPS dos QR Codes e o domínio do certificado. |
| `ARBORIZA_OWNER_DB_PASSWORD`, `ARBORIZA_APP_DB_PASSWORD` | Senhas distintas do proprietário das migrações e do papel de execução. Os papéis são provisionados na primeira inicialização do volume PostgreSQL. Para trocar as senhas de um banco existente, atualize também os papéis no PostgreSQL. |
| `DJANGO_SECRET_KEY`, `ARBORIZA_DADOS_KEY`, `ARBORIZA_INDICE_KEY` | Chave secreta do Django, chave Fernet e segredo dos índices de busca. Preserve os valores entre implantações. |
| `EMAIL_HOST`, `DEFAULT_FROM_EMAIL` | Servidor SMTP e remetente. Ajuste `EMAIL_PORT` (padrão 587), `EMAIL_USE_TLS` (padrão `true`), `EMAIL_HOST_USER` e `EMAIL_HOST_PASSWORD` conforme o provedor. |

Em Bash, use a mesma seleção de arquivos e o mesmo nome de projeto para construir, operar e atualizar a instalação. Para homologação, escolha um nome de projeto e um domínio próprios.

```bash
producao=(docker compose --env-file .env.production -p arboriza-producao -f compose.yaml -f compose.production.yaml)
"${producao[@]}" config --quiet
"${producao[@]}" build web
"${producao[@]}" up -d
"${producao[@]}" logs migrate
"${producao[@]}" exec web python manage.py check --deploy
```

O Caddy recebe as conexões HTTPS, serve `/static/` a partir do volume preenchido por `collectstatic` e encaminha as requisições do portal ao Gunicorn. O Django e o worker usam `config.settings.production` e o papel `arboriza_app`. O proprietário `arboriza_owner` executa as migrações. Para parar a instalação preservando banco, anexos e certificados, execute `"${producao[@]}" down`.

### Usar a imagem hospedada no GitHub

O workflow **ci/build** constrói e testa a imagem em pull requests para `main` e em pushes nessa branch. Somente a criação de uma tag Git no formato `vMAJOR.MINOR.PATCH`, como `v1.2.3`, habilita a publicação. O commit deve pertencer ao histórico de `main`. O release constrói a imagem Linux amd64 e publica exatamente o artefato aprovado pela suíte de código e pelo workflow **ci/integridade**.

Por exemplo, para lançar o commit atual de `origin/main` como `v1.2.3`, após integrar este workflow e escolher um número de versão disponível, execute:

```bash
git fetch origin main
git tag v1.2.3 origin/main
git push origin refs/tags/v1.2.3
```

A referência publicada será `ghcr.io/preflagarto/arboriza-lagarto:v1.2.3`. Após o push da imagem aprovada, **ci/release** cria um rascunho com notas automáticas e anexa `arboriza-lagarto-v1.2.3.tar.gz`, `SHA256SUMS` e a atestação assinada `arboriza-lagarto-v1.2.3.tar.gz.sigstore.json`. Em um segundo runner, baixa os anexos, confere o checksum e a proveniência, faz o pull anônimo da tag e compara a imagem obtida com o digest publicado e o conteúdo do arquivo. Quando todas as verificações passam, publica a Release com os comandos de pull por versão e por digest. O pacote contém a aplicação usada por web, worker, migrações e importador. PostgreSQL, Redis, Caddy e Mailpit vêm de seus registros de origem.

O teste anônimo exige visibilidade pública do **pacote** no GHCR. O toolkit assina a proveniência com a identidade OIDC do workflow e grava o bundle nos anexos da release usando `skipWrite: true`. O segundo runner usa `gh attestation verify --bundle` e exige o repositório, a referência da tag, o commit e o workflow de release esperados. Uma nova tentativa da mesma execução usa o workflow da tag original. [Toolkit de atestação](https://github.com/actions/toolkit/blob/main/packages/attest/README.md#storage)

No host de produção, com as variáveis da seção anterior configuradas, defina `ARBORIZA_IMAGE` com a referência por digest copiada da Release. Execute na raiz do checkout correspondente à imagem.

```bash
export ARBORIZA_IMAGE='ghcr.io/preflagarto/arboriza-lagarto@sha256:<digest>'
producao=(docker compose --env-file .env.production -p arboriza-producao -f compose.yaml -f compose.production.yaml -f compose.ghcr.yaml)
"${producao[@]}" config --quiet
"${producao[@]}" pull
"${producao[@]}" up -d --no-build
"${producao[@]}" logs migrate
```

## Iniciar o Django diretamente no host

Use Python 3.12 ou superior, `uv` e PostgreSQL 16 ou superior. Redis e o worker Celery atendem à contagem de acessos e às notificações. Na raiz do repositório, com o PostgreSQL em execução, instale as dependências e prepare o banco. Execute `createdb` apenas na primeira instalação, com um usuário autorizado a criar bancos.

```bash
uv sync --locked
createdb arboriza
uv run python manage.py migrate
uv run python manage.py runserver
```

Abra o [catálogo local](http://127.0.0.1:8000/). O perfil de desenvolvimento usa `postgresql:///arboriza`. Para usar outra conexão, defina `DATABASE_URL` antes de executar as migrações. O inventário começa vazio.

## Primeiro acesso da equipe

Em uma instalação nova, emita um código temporário no terminal do servidor.

```bash
docker compose exec web python manage.py preparar_administrador
```

Abra o endereço exibido, cole o código e informe nome, e-mail, matrícula, cargo e senha. O formulário cria o registro funcional e a conta juntos. Se a matrícula já estiver cadastrada e livre, informe o cargo correspondente. Após confirmar, entre no portal com o e-mail e a senha escolhidos.

O código vale 15 minutos. Executar o comando novamente substitui o anterior. Após criar a primeira conta administrativa, o formulário é desativado. Os próximos administradores são cadastrados pela API de servidores por um administrador autenticado.

Para executar no host, use `uv run python manage.py preparar_administrador` com o mesmo banco, cache Redis e perfil de configuração do portal.

## Migrar, revisar e publicar o acervo

**1. Preparar a cópia.** Copie `arvores.db` e a pasta `uploads/` da mesma instalação Flask para um diretório. Faça a cópia com o Flask parado ou use um backup consistente do SQLite com as fotos correspondentes. O comando de importação lê essa cópia e identifica cada ficha pelo ID original.

**2. Simular e importar.** Substitua o caminho abaixo pelo diretório da cópia.

```bash
uv run python manage.py importar_catalogo /caminho/da/copia --simular
uv run python manage.py importar_catalogo /caminho/da/copia
```

A simulação escreve o inventário na saída do terminal. Cada linha é um objeto JSON com o ID, os campos ausentes, os caminhos das fotos e os problemas encontrados. Fichas com o mesmo nome científico são sinalizadas para conferência. Na importação, cada ficha tem sua própria transação. O PostgreSQL conserva os textos, o slug, as datas e as fotos recuperadas de árvore, fruto e folha, com seus tipos e hashes SHA-256.

**3. Conferir o resultado.** Repita o segundo comando sobre a mesma cópia. O resumo deve classificar as fichas como `inalterada`. Uma cópia corrigida atualiza fichas pendentes. IDs ausentes na cópia são informados e seus registros são preservados. Alterações na origem após a revisão aparecem como divergências.

**4. Revisar no navegador.** Em `/revisao/legado/`, escolha uma ficha pendente, confira as imagens e selecione uma espécie ativa do catálogo municipal. Para publicar um exemplar, o bairro também precisa estar cadastrado e ativo. Em uma base nova, provisione os catálogos com as espécies e os bairros oficiais antes de iniciar a revisão. [Modelos de espécie e bairro](catalogos/models.py)

| Decisão | Resultado |
|---|---|
| `ESPECIE` | Registra a espécie confirmada, o revisor e a data. A ficha continua disponível no acervo histórico. |
| `PUBLICADA` | Exige bairro, endereço de referência, latitude, longitude, porte, estado fitossanitário e uma foto verificada. Gera o código municipal e a URL estável da árvore. Os endereços históricos dessa ficha passam a redirecionar para o exemplar. |

**5. Exportar para uso offline.** Baixe o ZIP em `/baixar-todos-html` ou `/exportar-todas`, descompacte-o e abra `index.html`. Mantenha o índice e as fichas `arvore-0001.html`, `arvore-0002.html` etc. na mesma pasta. Os links são relativos, e os arquivos incorporam as imagens, as marcas institucionais, os estilos e os scripts. Para baixar apenas o índice, use `/exportar-catalogo`. Para uma única ficha, use `/arvores/<id_origem>/exportar`.

## Usar o portal

No catálogo e no mapa, busque pelo código, nome popular, nome científico ou endereço. O marcador abre um cartão com a foto principal, o estado da árvore e o link da ficha. A ficha reúne a galeria, os dados botânicos, as intervenções e os comentários. As placas em SVG e PNG apontam para essa mesma URL após edições ou supressão. O mapa usa Leaflet 1.9.4 e MarkerCluster 1.5.3 distribuídos com o projeto e carrega os mapas de fundo do OpenStreetMap.

O cidadão entra por e-mail e senha. Em `/conta/`, pode atualizar telefone e senha, acompanhar seus protocolos e consultar os pareceres recebidos. A recuperação envia um link com validade de uma hora. Solicitar outro link invalida o anterior. Para denunciar um exemplar conhecido, use o link da ficha. Para um local sem árvore catalogada, abra `/denuncias/nova/`, informe o bairro e escolha o ponto no mapa, use o GPS ou preencha as coordenadas.

Na gestão, cadastre espécies e bairros antes de registrar exemplares. O cadastro de árvore exige ao menos uma fotografia. A ficha oferece à equipe os comandos para edição e registro de intervenção. A supressão preserva a ficha, o código e o histórico. Na fila de denúncias, a equipe filtra os casos, abre o protocolo e registra análise, vistoria, conclusão ou improcedência com parecer e evidências.

O painel público mostra árvores por bairro, as dez espécies com maior número de exemplares e a porcentagem de denúncias concluídas sobre o total recebido. O painel da equipe também mostra as dez árvores mais acessadas. O cache deduplica visitas à mesma ficha por sessão ou IP por 30 minutos, e o worker consolida os acessos no PostgreSQL.

## API Django

Os identificadores das rotas da API são UUIDs. As listagens paginadas aceitam `page`. As consultas públicas podem ser feitas diretamente no navegador, por exemplo em [uma busca por ipê](http://127.0.0.1:8000/api/arvores/?busca=ip%C3%AA). Nas rotas protegidas, use sessão autenticada ou autenticação HTTP Basic sobre HTTPS. Requisições de escrita com sessão exigem token CSRF.

| Operação | Método e rota | Quem pode usar |
|---|---|---|
| Listar árvores e consultar uma ficha | `GET /api/arvores/` e `GET /api/arvores/<uuid>/` | Público |
| Cadastrar e editar exemplar | `POST /api/arvores/` e `PATCH /api/arvores/<uuid>/` | Técnico ou administrador |
| Obter os pontos em GeoJSON | `GET /api/mapa/` | Público |
| Listar e publicar comentários | `GET` e `POST /api/arvores/<uuid>/comentarios/` | Leitura pública e publicação por cidadão |
| Editar ou excluir comentário | `PATCH` e `DELETE /api/comentarios/<uuid>/` | Autor |
| Moderar comentários | `GET /api/moderacao/` e `POST /api/moderacao/<uuid>/` com `motivo` | Administrador |
| Abrir denúncia | `POST /api/denuncias/` | Cidadão |
| Registrar intervenção | `POST /api/arvores/<uuid>/intervencoes/` | Técnico ou administrador |
| Listar denúncias e consultar detalhes | `GET /api/denuncias/` e `GET /api/denuncias/<uuid>/` | Cidadão autenticado vê suas denúncias. A equipe vê toda a fila. |
| Baixar anexo | `GET /api/denuncias/<uuid>/anexos/<anexo_uuid>/` | Titular da denúncia ou equipe |
| Tramitar denúncia | `POST /api/denuncias/<uuid>/tramitacoes/` | Técnico ou administrador |
| Consultar indicadores | `GET /api/indicadores/` | Técnico ou administrador |
| Exportar CSV UTF-8 ou PDF | `GET /api/arvores/exportar/` e `GET /api/denuncias/exportar/` | Técnico ou administrador |
| Listar e revisar fichas históricas | `GET /api/legado/fichas/` e `POST /api/legado/fichas/<uuid>/revisar/` | Técnico ou administrador |
| Listar, cadastrar e editar servidores | `GET` e `POST /api/servidores/`, `PATCH /api/servidores/<uuid>/` | Administrador |
| Gerenciar parâmetros | `GET` e `POST /api/parametros/{tipo}/`, `PATCH /api/parametros/{tipo}/<uuid>/` com `bairros`, `especies` ou `categorias` | Administrador |
| Consultar auditoria | `GET /api/auditoria/` com filtros opcionais `usuario` (UUID), `acao`, `inicio` e `fim` (datas inclusivas) | Administrador |

A lista de árvores aceita `busca`, `bairro`, `especie` e `estado`. A fila de denúncias aceita `status`, `bairro`, `arvore` e `data_abertura` (`AAAA-MM-DD`). Bairro, espécie e árvore são filtrados por UUID. Cada exportação aceita os filtros da listagem correspondente e o parâmetro `formato=csv` (padrão) ou `formato=pdf`. A fila e o catálogo também oferecem links para exportar a seleção atual.

| Escrita | Campos da requisição |
|---|---|
| Árvore | `especie` e `bairro` por UUID, `porte_estimado`, `estado_fitossanitario`, `endereco_referencia`, `latitude`, `longitude` e `fotos`. Para substituir uma foto ativa em uma edição, envie também seu UUID em `substituir_foto`. |
| Denúncia | `categoria` (UUID), `descricao`, e `arvore` (UUID) ou `bairro` (UUID), `latitude` e `longitude`. Fotos opcionais. |
| Intervenção | `tipo_acao`, `data_intervencao`, `parecer_tecnico`, `estado_resultante` |
| Tramitação | `status_novo`, `parecer_tecnico` e, opcionalmente, `observacoes_vistoria` |
| Revisão | `situacao` e `especie`. Para `PUBLICADA`, incluir `bairro`, `endereco_referencia`, `latitude`, `longitude`, `porte_estimado`, `estado_fitossanitario`, `foto_confirmada` e `foto_sha256`. A fila aceita `?situacao=PENDENTE` e retorna o tipo e o hash da foto. |
| Servidor | `nome_completo`, `email`, `password`, `matricula`, `cargo` e `perfil` (`TECNICO` ou `ADMINISTRADOR`) |

Envie as fotografias como `multipart/form-data`, repetindo o campo `fotos`. A aplicação aceita JPEG, PNG e WebP de até 5 MB e converte as imagens para WebP, com lado maior de até 1.800 pixels. Fotos de denúncia e de providência técnica usam a rota privada de anexos.

## Configuração e operação

O projeto usa Django 5.2 LTS e Django REST Framework. Diretamente no host, o Django lê `.env` da raiz do projeto. Variáveis já definidas no processo têm precedência. O comando `manage.py` seleciona `config.settings.local` por padrão. O WSGI e o worker Celery selecionam `config.settings.production`. Para usar outro perfil, defina `DJANGO_SETTINGS_MODULE` no processo que inicia o Django. [Configurações Django](config/settings/)

Para usar o arquivo de produção diretamente no host, preencha também `DJANGO_ALLOWED_HOSTS` e `DATABASE_URL` nele. O comando abaixo seleciona o perfil e o arquivo para uma verificação. No Compose, use os comandos da seção de HTTPS acima.

```bash
DJANGO_SETTINGS_MODULE=config.settings.production ARBORIZA_ENV_FILE=.env.production uv run python manage.py check --deploy
```

| Variável | Uso |
|---|---|
| `DJANGO_SETTINGS_MODULE` | Seleciona `config.settings.local`, `config.settings.test` ou `config.settings.production`. |
| `DATABASE_URL`, `TEST_DATABASE_URL` | Conexões PostgreSQL da aplicação e dos testes. `DATABASE_URL` é obrigatória em produção. |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Obrigatórias em produção. Informe os hosts separados por vírgula e sirva a aplicação por HTTPS. |
| `PUBLIC_BASE_URL` | Origem HTTPS permanente do portal, por exemplo `https://arboriza.exemplo.org`. Defina antes de imprimir placas ou enviar links de recuperação. O padrão em produção usa o primeiro host permitido. |
| `ARBORIZA_DADOS_KEY`, `ARBORIZA_INDICE_KEY` | Chaves independentes e obrigatórias em produção. A primeira usa o formato de `Fernet.generate_key()` e protege os dados pessoais. A segunda é um segredo aleatório usado nos índices HMAC de e-mail e CPF. Preserve ambas para restaurar o banco. |
| `REDIS_URL`, `CELERY_BROKER_URL` | O cache usa `redis://localhost:6379/1` e a fila usa `redis://localhost:6379/0` por padrão. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Conexão SMTP e remetente das notificações. |
| `ARBORIZA_ANEXOS_DIR` | Diretório privado de anexos anteriores à etapa 4. Novas fotos são armazenadas no PostgreSQL na mesma transação do registro. O padrão é `instance/denuncias/`. |

**Notificações.** A tramitação grava o parecer, a mudança de estado, a notificação e a auditoria na mesma transação. O e-mail entra na fila após o commit. Para processá-lo localmente, mantenha o Redis em execução e inicie o worker em outro terminal Bash.

```bash
DJANGO_SETTINGS_MODULE=config.settings.local uv run celery -A config worker
```

Após restabelecer o broker ou o SMTP, execute `uv run python manage.py reenviar_notificacoes` para reenfileirar os avisos pendentes ou com falha.

**Auditoria e permissões.** Separe o papel PostgreSQL proprietário das tabelas, usado nas migrações, do papel de execução da aplicação e do worker. Após migrar, use a conexão do proprietário para configurar o papel de execução já provisionado. Substitua `arboriza_app` pelo nome real.

```bash
uv run python manage.py configurar_auditoria arboriza_app
uv run python manage.py configurar_auditoria arboriza_app --verificar
```

O comando concede `SELECT` e `INSERT` na tabela de auditoria e confere os privilégios efetivos. O importador precisa de leitura e escrita nas tabelas de fichas e fotos legadas. A publicação também usa `USAGE` na sequência `inventario_arvore_id_seq` para reservar o código municipal.

## Executar o painel Flask legado

Para editar a instalação SQLite original, execute na raiz do repositório, após `uv sync --locked` com as dependências de desenvolvimento.

```bash
uv run python app.py --host 127.0.0.1 --porta 5000
```

O [painel Flask local](http://127.0.0.1:5000/) permite cadastrar e editar fichas e exportar o catálogo. Ele funciona sem login e deve ser usado em ambiente confiável. Preserve `instance/arvores.db` e `instance/uploads/` ao atualizar a instalação. Para usar outra pasta de dados, defina `ARBORIZA_DATA_DIR`. A identidade visual e os créditos das exportações são compartilhados com o Django. [Formato do catálogo e equipe técnica](legado/formato.py)

## Testes e documentação do projeto

A etapa 5 inclui os ensaios de navegador, o monitoramento mensal, os backups e a recuperação em um banco novo. [Resultados e roteiro de homologação](operacao/README.md)

Com PostgreSQL disponível, use uma conta de testes com permissão `CREATEDB`. O pytest cria bancos isolados, usa cache e e-mail em memória e executa as tarefas Celery de forma síncrona. A suíte cobre os fluxos de campo, a privacidade das denúncias, a recuperação de senha, a concorrência nas restrições de unicidade, a moderação, os relatórios, a auditoria e as exportações legadas. Quando disponíveis, `zbarimg` decodifica o QR gerado e `pdftotext` confere os dados filtrados nos PDFs.

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run python manage.py makemigrations --check --dry-run
uv run pytest -n auto
```

Para validar a configuração de implantação, disponibilize as variáveis obrigatórias de produção e execute `uv run python manage.py check --deploy --settings=config.settings.production`.

O escopo funcional, a modelagem e as próximas entregas estão nos documentos do projeto. [Requisitos](requisitos.md) · [Modelagem de dados](modelagem.md) · [Plano de migração](plan.md) · [Diretrizes de desenvolvimento](AGENT.md)

O catálogo público usa HTMX e Alpine.js locais e utilitários do Tailwind com as cores do portal. Os arquivos compilados acompanham o repositório e são distribuídos pelo `collectstatic`. Após alterar as classes nos templates do catálogo, as dependências de interface ou a folha `inventario/ui/catalogo.css`, execute `npm ci` e `npm run build` e inclua os estáticos atualizados na alteração.
