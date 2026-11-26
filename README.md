# Arboriza Lagarto — SEMDU | Gerador de HTML estático

Versão corrigida, sem login. Rode o Flask apenas para cadastrar/editar; o resultado é HTML estático independente (fichas + catálogo).

## Iniciar no Windows

1. Extraia o ZIP em uma pasta. Se estiver atualizando, **guarde e mantenha sua pasta `instance/` original** com `arvores.db` e `uploads/`.
2. Feche qualquer outra cópia do Arboriza rodando na **porta 5000**.
3. Execute `iniciar_windows.bat`. O programa instala Flask/Pillow na primeira execução; depois pode funcionar sem internet.
4. Após aparecer `Running on` no terminal, abra **http://127.0.0.1:5000** no próprio computador.
5. Se quiser usar outro computador no mesmo Wi-Fi, acesse **http://IP-DO-COMPUTADOR:5000**. Confira o IPv4 com `ipconfig`.

**Atenção**: o painel não tem senha/login, conforme solicitado. Não disponibilize o servidor na internet ou em rede Wi-Fi pública. Use apenas em rede confiável.

## Exportar HTML (objetivo principal)

- Painel: **BAIXAR TODOS OS HTMLs (ZIP)** — entrega todos os arquivos `arvore-0001.html`, `arvore-0002.html`, ... + `index.html` do catálogo, com CSS, JS e imagens dentro de cada HTML.
- Painel: **Baixar somente catálogo (index.html)** — baixa o catálogo isoladamente. Os links para árvores somente funcionam se as páginas correspondentes estiverem na **mesma pasta**.
- Cartão de cada árvore: botão com símbolo **↓** — baixa apenas sua ficha HTML.
- Ficha de edição: botão **Exportar HTML** — mesma exportação individual.

Descompacte o ZIP **dos HTMLs exportados** e publique tudo junto em um host estático. **Não é necessário publicar o Flask**, o banco de dados ou as imagens separadamente. Os arquivos podem ser abertos localmente e enviados a hospedagens estáticas.

## Branding e equipe técnica

As imagens `static/semdu_prefeitura.png` e `static/brasao_lagarto.webp` e os seis integrantes da equipe constam no cabeçalho e no rodapé das fichas e do catálogo. As imagens são transformadas em `data:` URI pelo Flask na hora de exportar. Os nomes ficam configurados em `EQUIPE_TECNICA` em [legado/formato.py](legado/formato.py).

## Pastas

- `app.py`: Flask, SQLite, cadastro, edições, exportações.
- `templates/home.html`: botões de exportação e painel.
- `templates/public.html`: página estática por árvore.
- `templates/catalog.html`: catálogo estático `index.html`.
- `static/`: imagens institucionais e estilos/scripts do painel.
- `instance/`: banco e fotos **de sua instalação atual** (não vem dentro deste ZIP).

## Endereços / rotas

- `/` painel
- `/catalogo` catálogo público dinâmico para prévia
- `/arvores/<id>/exportar` baixar HTML individual
- `/exportar-catalogo` baixar `index.html`
- `/baixar-todos-html` ou `/exportar-todas` baixar ZIP com todo o site HTML estático

## Testes

Após instalar as dependências, opcionalmente instale `pytest` e execute `python -m pytest tests/ -q` na pasta do projeto.

## Base Django do inventário municipal

A aplicação Django tem banco próprio. O painel Flask e as exportações existentes continuam disponíveis pelos comandos acima. Para preparar a nova base, use Python 3.12 ou superior, `uv`, PostgreSQL 16 ou superior e Redis. Execute na raiz do repositório com uma conta PostgreSQL que possa criar o banco local.

```bash
uv sync --locked
createdb arboriza
uv run python manage.py migrate
uv run python manage.py runserver
```

O perfil local usa `postgresql:///arboriza`. Para outro banco, defina `DATABASE_URL`. O catálogo HTML abre em `/`. A API pública do Django REST Framework oferece uma lista paginada em `/api/arvores/` e a consulta individual em `/api/arvores/<uuid>/`. O catálogo municipal começa vazio. Para trazer as fichas do SQLite, siga a seção de migração abaixo.

| Configuração | Uso |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` é o padrão do comando de gestão. O WSGI e o worker usam `config.settings.production` por padrão. |
| `DATABASE_URL`, `TEST_DATABASE_URL` | URLs PostgreSQL da aplicação e da conexão usada pelo pytest para criar seus bancos. Por padrão os testes usam a conexão local a `arboriza`. O usuário de testes precisa de permissão `CREATEDB`. |
| `REDIS_URL`, `CELERY_BROKER_URL` | O cache e a fila Celery usam, por padrão, os bancos Redis locais 1 e 0, respectivamente. Para iniciar um worker local, use `DJANGO_SETTINGS_MODULE=config.settings.local uv run celery -A config worker`. |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Em produção, definir uma chave secreta e os nomes de host separados por vírgulas. O perfil de produção também exige `DATABASE_URL` e HTTPS. |
| `ARBORIZA_DADOS_KEY`, `ARBORIZA_INDICE_KEY` | Chaves privadas independentes para criptografar os dados de contato e localizar contas ativas por e-mail ou CPF. Configurá-las antes de criar contas e preservá-las junto ao procedimento de restauração. A primeira usa o formato de `cryptography.fernet.Fernet.generate_key()`. Para a segunda, usar um segredo aleatório de 32 bytes ou mais. |

As 17 entidades estão distribuídas em cinco aplicações. No banco, duas relações um para um e uma restrição em `Usuario` garantem que cada conta tenha exatamente um perfil compatível. O índice do CPF fica na tabela da conta para que o PostgreSQL imponha a unicidade apenas entre contas ativas. A chave numérica interna, o UUID público e o código municipal de cada árvore têm funções distintas.

Execute `uv run pytest -n auto` para testar o esquema no PostgreSQL e as exportações do Flask. O perfil de testes usa cache em memória e tarefas Celery síncronas. A sequência completa das verificações de qualidade consta no [plano de migração](plan.md).

### Operações por domínio

| Rota | Acesso e finalidade |
|---|---|
| `GET /` e `GET /api/arvores/` | Consulta pública. Aceitam `busca`, `bairro` e `especie` (UUID), e `estado`. A lista inclui as fotos ativas. |
| `POST /api/arvores/<uuid>/intervencoes/` | Técnicos e administradores informam `tipo_acao`, `data_intervencao`, `parecer_tecnico` e `estado_resultante`. A intervenção e o estado da árvore são gravados juntos. |
| `GET /api/denuncias/` e `GET /api/denuncias/<uuid>/` | Cada cidadão vê suas denúncias. A equipe pode consultar toda a fila. Filtros da lista incluem `status`, `bairro`, `arvore` e `data_abertura` (AAAA-MM-DD). |
| `GET /api/denuncias/<uuid>/anexos/<anexo_uuid>/` | O download verifica o acesso à denúncia e o vínculo do anexo. Configure `ARBORIZA_ANEXOS_DIR` como diretório privado de mídia. O campo `url_arquivo` da foto guarda a chave relativa a esse diretório. |
| `POST /api/denuncias/<uuid>/tramitacoes/` | A equipe informa `status_novo`, `parecer_tecnico` e, opcionalmente, `observacoes_vistoria`. Durante uma etapa aberta, pode registrar um novo parecer mantendo o status. |
| `GET /api/indicadores/`, `GET /api/arvores/exportar/` e `GET /api/denuncias/exportar/` | Técnicos e administradores consultam totais e exportam CSV UTF-8 com os filtros da listagem correspondente. |
| `POST /api/servidores/` | Um administrador autenticado cadastra a conta funcional com `nome_completo`, `email`, `password`, `matricula`, `cargo` e `perfil` (`TECNICO` ou `ADMINISTRADOR`). O primeiro administrador pode ser provisionado localmente via `createsuperuser`, indicando um perfil de servidor existente. |

O cadastro de servidores, o registro de intervenções e a tramitação de denúncias gravam a auditoria na mesma transação. O log identifica o servidor, a operação, o registro afetado e a mudança. O primeiro administrador responde pelo próprio cadastro inicial.

**Permissões do PostgreSQL.** Use um papel proprietário para migrações e outro papel para o processo web e o worker. Após migrar, execute o primeiro comando abaixo com a conexão do proprietário. Substitua `arboriza_app` pelo papel de execução já provisionado para as tabelas de negócio. O segundo comando pode ser executado com a conexão da aplicação.

```bash
uv run python manage.py configurar_auditoria arboriza_app
uv run python manage.py configurar_auditoria arboriza_app --verificar
```

O comando concede somente `SELECT` e `INSERT` na tabela de auditoria e verifica os privilégios efetivos, inclusive os herdados. A configuração é revertida se o papel retiver permissões incompatíveis.

**Notificações.** A tramitação cria uma notificação persistente e agenda a tarefa Celery após o commit. Configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` e `DEFAULT_FROM_EMAIL` para o SMTP do município. Após uma falha do broker ou do SMTP, `uv run python manage.py reenviar_notificacoes` recoloca os e-mails pendentes ou com falha na fila. O reenvio reutiliza a notificação original.

### Migrar o catálogo Flask

Prepare uma **cópia consistente da mesma instalação** com `arvores.db` e a pasta `uploads/` lado a lado. Faça a cópia com o Flask parado ou use o mecanismo de backup do SQLite e uma cópia correspondente das fotos. O importador abre o SQLite em modo de leitura. Use a conexão do proprietário para as migrações Django.

```bash
uv run python manage.py migrate
uv run python manage.py importar_catalogo /caminho/da/copia --simular
uv run python manage.py importar_catalogo /caminho/da/copia
uv run python manage.py importar_catalogo /caminho/da/copia
```

A simulação lista, por ID, campos ausentes, caminhos das fotos, problemas de leitura e possíveis duplicidades pelo nome científico. Cada linha da saída é um objeto JSON. Na segunda importação da mesma cópia, o resumo deve indicar as fichas como `inalterada`. Compare o total de origem com o inventário e confira os IDs ausentes na cópia antes da virada.

O papel que importa a cópia precisa de leitura e escrita nas tabelas de fichas e fotos legadas. Na publicação, o papel da aplicação também precisa de `USAGE` na sequência `inventario_arvore_id_seq` para reservar o identificador municipal.

Cada ficha é importada em sua própria transação. O PostgreSQL guarda a linha de origem, incluindo ID, slug e datas, e os bytes das fotos com seus tipos e SHA-256. Uma interrupção permite reexecutar o comando. Enquanto a ficha aguarda revisão, uma cópia corrigida pode atualizar os dados ou recuperar uma foto. A falta de um arquivo já recuperado é registrada no inventário. Fichas que desapareceram da cópia são listadas e preservadas. Divergências em fichas já revisadas são relatadas para conferência.

**Revisão técnica.** No navegador, abra `/revisao/legado/` e entre com uma conta de técnico ou administrador. Escolha a ficha, confira a descrição e as fotos e registre a decisão usando os catálogos de espécies e bairros do município.

Pela API, técnicos e administradores consultam `GET /api/legado/fichas/?situacao=PENDENTE`. A resposta contém o UUID da ficha, os dados originais, o inventário e, para cada foto recuperada, o tipo, o endereço de consulta e o hash. Envie a decisão a `POST /api/legado/fichas/<uuid>/revisar/`, usando os UUIDs da espécie e do bairro dos catálogos municipais.

| Decisão | Campos e resultado |
|---|---|
| `ESPECIE` | Enviar `situacao` e `especie`. A ficha botânica continua acessível no catálogo histórico. |
| `PUBLICADA` | Enviar também `bairro`, `endereco_referencia`, `latitude`, `longitude`, `porte_estimado`, `estado_fitossanitario`, `foto_confirmada` (por exemplo, `foto_arvore`) e `foto_sha256` da imagem verificada. A resposta traz o código municipal e a URL estável do exemplar. |

A decisão registra o servidor e a data da revisão em separado dos dados de origem. O catálogo municipal em `/` lista os exemplares validados. O catálogo histórico em `/catalogo` e os arquivos `arvore-0001.html`, `arvore-0002.html` etc. continuam acessíveis. As URLs antigas das fichas passam a redirecionar para o exemplar após a confirmação.

**Exportação offline.** No Django, `/arvores/<id_origem>/exportar` entrega a ficha histórica individual, `/exportar-catalogo` entrega o índice e `/baixar-todos-html` ou `/exportar-todas` entrega o ZIP do acervo importado. Descompacte o ZIP e abra `index.html`. As fichas usam links relativos e levam as fotos, as marcas institucionais, os estilos e os scripts no próprio HTML.
