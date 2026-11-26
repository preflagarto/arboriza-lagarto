# Arboriza Lagarto

O Arboriza Lagarto é o inventário de árvores da SEMDU de Lagarto (SE). No portal Django, a população consulta os exemplares catalogados, com espécie, bairro, estado fitossanitário e fotos. A equipe municipal revisa fichas históricas, registra intervenções e acompanha denúncias ambientais.

| Para | Onde acessar no Django |
|---|---|
| Consultar o inventário municipal | `/` para a lista e `/arvores/<uuid>/` para a página de um exemplar |
| Consultar o acervo histórico importado | `/catalogo` para a lista e `/catalogo/arvore/<id_origem>` para a ficha |
| Revisar fichas como técnico ou administrador | `/revisao/legado/` |
| Levar o acervo histórico para uso offline | `/baixar-todos-html` |

Uma ficha histórica pode descrever uma espécie inteira. Ela ganha um código municipal e uma página de exemplar quando um servidor confirma a árvore em campo. A instalação original em Flask continua disponível para editar o acervo SQLite e gerar as exportações existentes.

## Iniciar o Django localmente

Use Python 3.12 ou superior, `uv` e PostgreSQL 16 ou superior. Na raiz do repositório, com o PostgreSQL em execução, instale as dependências e prepare o banco. Execute `createdb` apenas na primeira instalação, com um usuário autorizado a criar bancos.

```bash
uv sync --locked
createdb arboriza
uv run python manage.py migrate
uv run python manage.py runserver
```

Abra o [catálogo local](http://127.0.0.1:8000/). O perfil de desenvolvimento usa `postgresql:///arboriza`. Para usar outra conexão, defina `DATABASE_URL` antes de executar as migrações. O inventário começa vazio.

### Primeiro acesso da equipe

O primeiro administrador precisa de um registro funcional. Em uma instalação nova, abra `uv run python manage.py shell` e execute o trecho abaixo com a matrícula e o cargo reais.

```python
from identidade.models import Servidor

servidor = Servidor.objects.create(
    matricula=input("Matrícula: "), cargo=input("Cargo: ")
)
print(servidor.pk)
```

Saia do shell e execute `uv run python manage.py createsuperuser`. Informe o e-mail, o nome completo, a chave numérica do servidor e a senha. Se o registro funcional já existir, use a chave existente. Entre em `/revisao/legado/` com o e-mail e a senha. A partir daí, o administrador pode cadastrar outros técnicos e administradores pela API.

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

## API Django

Os identificadores das rotas da API são UUIDs. As listagens paginadas aceitam `page`. As consultas públicas podem ser feitas diretamente no navegador, por exemplo em [uma busca por ipê](http://127.0.0.1:8000/api/arvores/?busca=ip%C3%AA). Nas rotas protegidas, use sessão autenticada ou autenticação HTTP Basic sobre HTTPS. Requisições de escrita com sessão exigem token CSRF.

| Operação | Método e rota | Quem pode usar |
|---|---|---|
| Listar árvores e consultar uma ficha | `GET /api/arvores/` e `GET /api/arvores/<uuid>/` | Público |
| Registrar intervenção | `POST /api/arvores/<uuid>/intervencoes/` | Técnico ou administrador |
| Listar denúncias e consultar detalhes | `GET /api/denuncias/` e `GET /api/denuncias/<uuid>/` | Cidadão autenticado vê suas denúncias. A equipe vê toda a fila. |
| Baixar anexo | `GET /api/denuncias/<uuid>/anexos/<anexo_uuid>/` | Titular da denúncia ou equipe |
| Tramitar denúncia | `POST /api/denuncias/<uuid>/tramitacoes/` | Técnico ou administrador |
| Consultar indicadores | `GET /api/indicadores/` | Técnico ou administrador |
| Exportar CSV UTF-8 | `GET /api/arvores/exportar/` e `GET /api/denuncias/exportar/` | Técnico ou administrador |
| Listar e revisar fichas históricas | `GET /api/legado/fichas/` e `POST /api/legado/fichas/<uuid>/revisar/` | Técnico ou administrador |
| Cadastrar servidor | `POST /api/servidores/` | Administrador |

A lista de árvores aceita `busca`, `bairro`, `especie` e `estado`. A fila de denúncias aceita `status`, `bairro`, `arvore` e `data_abertura` (`AAAA-MM-DD`). Bairro, espécie e árvore são filtrados por UUID. Cada exportação CSV aceita os filtros da listagem correspondente.

| Escrita | Campos da requisição |
|---|---|
| Intervenção | `tipo_acao`, `data_intervencao`, `parecer_tecnico`, `estado_resultante` |
| Tramitação | `status_novo`, `parecer_tecnico` e, opcionalmente, `observacoes_vistoria` |
| Revisão | `situacao` e `especie`. Para `PUBLICADA`, incluir `bairro`, `endereco_referencia`, `latitude`, `longitude`, `porte_estimado`, `estado_fitossanitario`, `foto_confirmada` e `foto_sha256`. A fila aceita `?situacao=PENDENTE` e retorna o tipo e o hash da foto. |
| Servidor | `nome_completo`, `email`, `password`, `matricula`, `cargo` e `perfil` (`TECNICO` ou `ADMINISTRADOR`) |

## Configuração e operação

O projeto usa Django 5.2 LTS e Django REST Framework. O comando `manage.py` usa `config.settings.local` por padrão. O WSGI e o worker Celery usam `config.settings.production`. Defina as variáveis no ambiente dos processos. [Configurações Django](config/settings/)

| Variável | Uso |
|---|---|
| `DJANGO_SETTINGS_MODULE` | Seleciona `config.settings.local`, `config.settings.test` ou `config.settings.production`. |
| `DATABASE_URL`, `TEST_DATABASE_URL` | Conexões PostgreSQL da aplicação e dos testes. `DATABASE_URL` é obrigatória em produção. |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Obrigatórias em produção. Informe os hosts separados por vírgula e sirva a aplicação por HTTPS. |
| `ARBORIZA_DADOS_KEY`, `ARBORIZA_INDICE_KEY` | Chaves independentes e obrigatórias em produção. A primeira usa o formato de `Fernet.generate_key()` e protege os dados pessoais. A segunda é um segredo aleatório usado nos índices HMAC de e-mail e CPF. Preserve ambas para restaurar o banco. |
| `REDIS_URL`, `CELERY_BROKER_URL` | O cache usa `redis://localhost:6379/1` e a fila usa `redis://localhost:6379/0` por padrão. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Conexão SMTP e remetente das notificações. |
| `ARBORIZA_ANEXOS_DIR` | Diretório privado das fotos de denúncias. O padrão é `instance/denuncias/`. |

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

Com PostgreSQL disponível, use uma conta de testes com permissão `CREATEDB`. O pytest cria bancos isolados, usa cache e e-mail em memória e executa as tarefas Celery de forma síncrona. A suíte cobre permissões, rollback de auditoria, importação repetida, revisão técnica, exportação offline e regressões do Flask.

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run python manage.py makemigrations --check --dry-run
uv run pytest -n auto
```

Para validar a configuração de implantação, disponibilize as variáveis obrigatórias de produção e execute `uv run python manage.py check --deploy --settings=config.settings.production`.

O escopo funcional, a modelagem e as próximas entregas estão nos documentos do projeto. [Requisitos](requisitos.md) · [Modelagem de dados](modelagem.md) · [Plano de migração](plan.md) · [Diretrizes de desenvolvimento](AGENT.md)
