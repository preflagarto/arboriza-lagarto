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

As imagens `static/semdu_prefeitura.png` e `static/brasao_lagarto.webp` e os seis integrantes da equipe constam no cabeçalho e no rodapé das fichas e do catálogo. As imagens são transformadas em `data:` URI pelo Flask na hora de exportar. Os nomes ficam configurados em `EQUIPE_TECNICA` no arquivo `app.py`.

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

O perfil local usa `postgresql:///arboriza`. Para outro banco, defina `DATABASE_URL`. O catálogo HTML abre em `/`. A API pública do Django REST Framework oferece uma lista paginada em `/api/arvores/` e a consulta individual em `/api/arvores/<uuid>/`. O catálogo começa vazio. A importação do SQLite faz parte da etapa 3 do plano.

| Configuração | Uso |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` é o padrão do comando de gestão. O WSGI e o worker usam `config.settings.production` por padrão. |
| `DATABASE_URL`, `TEST_DATABASE_URL` | URLs PostgreSQL da aplicação e da conexão usada pelo pytest para criar seus bancos. Por padrão os testes usam a conexão local a `arboriza`. O usuário de testes precisa de permissão `CREATEDB`. |
| `REDIS_URL`, `CELERY_BROKER_URL` | O cache e a fila Celery usam, por padrão, os bancos Redis locais 1 e 0, respectivamente. Para iniciar um worker local, use `DJANGO_SETTINGS_MODULE=config.settings.local uv run celery -A config worker`. |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` | Em produção, definir uma chave secreta e os nomes de host separados por vírgulas. O perfil de produção também exige `DATABASE_URL` e HTTPS. |
| `ARBORIZA_DADOS_KEY`, `ARBORIZA_INDICE_KEY` | Chaves privadas independentes para criptografar os dados de contato e localizar contas ativas por e-mail ou CPF. Configurá-las antes de criar contas e preservá-las junto ao procedimento de restauração. A primeira usa o formato de `cryptography.fernet.Fernet.generate_key()`. Para a segunda, usar um segredo aleatório de 32 bytes ou mais. |

As 17 entidades estão distribuídas em cinco aplicações. No banco, duas relações um para um e uma restrição em `Usuario` garantem que cada conta tenha exatamente um perfil compatível. O índice do CPF fica na tabela da conta para que o PostgreSQL imponha a unicidade apenas entre contas ativas. A chave numérica interna, o UUID público e o código municipal de cada árvore têm funções distintas.

Execute `uv run pytest -n auto` para testar o esquema no PostgreSQL e as exportações do Flask. O perfil de testes usa cache em memória e tarefas Celery síncronas. A sequência completa das verificações de qualidade consta no [plano de migração](plan.md).
