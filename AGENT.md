# AGENT.md

## 1. Contexto e Stack Corporativa
Aplicação backend empresarial desenvolvida em **Python 3.12+** e **Django 5.2 LTS**, seguindo arquitetura modular orientada a domínio.
- **API:** Django REST Framework (DRF) ou Django Ninja (endpoints tipados com Pydantic).
- **Banco de Dados & Cache:** PostgreSQL 16+ e Redis.
- **Processamento Assíncrono:** Celery (com broker Redis/RabbitMQ).
- **Gerenciamento de Dependências e Qualidade:** `uv` (pacotes), `ruff` (linter/formatter), `mypy` com `django-stubs` (checagem estática de tipos) e `pytest-django` (testes).

---

## 2. Comandos Essenciais de Verificação
Execute sempre em modo não interativo antes de finalizar qualquer tarefa:

- **Instalar/sincronizar dependências:** `uv sync`
- **Lint e formatação:** `uv run ruff check . && uv run ruff format --check .`
- **Checagem estática de tipos:** `uv run mypy .`
- **Verificar migrações pendentes sem criá-las:** `uv run python manage.py makemigrations --check --dry-run`
- **Rodar suíte de testes:** `uv run pytest -n auto`
- **Validar configuração de produção:** `uv run python manage.py check --deploy`

---

## 3. Arquitetura Empresarial (Padrão Service & Selector)
Adote separação estrita de responsabilidades inspirada no *HackSoftware Django Styleguide*. Não concentre lógica de negócio em *Views*, *Serializers* ou *Models*.

- **`models.py` (Domínio e Schema):** Define apenas campos, constraints de banco (`UniqueConstraint`, `CheckConstraint`), índices, `Meta` e propriedades simples sem efeitos colaterais. Nunca sobrescreva `save()` ou `delete()` para orquestrar regras de negócio.
- **`services.py` (Escrita e Mutações):** Toda criação, atualização, exclusão ou integração externa deve residir em funções ou classes de serviço tipadas, decoradas com `@transaction.atomic`.
- **`selectors.py` (Leitura e Consultas):** Toda consulta complexa, filtragem, agregação ou busca otimizada deve residir em *selectors* dedicados, retornando `QuerySet` ou DTOs/dataclasses tipados.
- **`apis.py` / `views.py` (Camada HTTP):** Deve ser fina (*thin views*). Responsável exclusivamente por autenticar/autorizar, validar payload de entrada (Serializer/Schema), invocar um *service* ou *selector* e serializar a resposta.
- **`signals.py` (Uso Restrito):** Evite *Django Signals* para regras de negócio críticas (geram acoplamento implícito e dificultam rastreabilidade). Prefira chamadas explícitas dentro dos *services*.

---

## 4. Banco de Dados, ORM e Performance
- **Prevenção de N+1:** É obrigatório usar `select_related()` para relações `ForeignKey`/`OneToOne` e `prefetch_related()` para `ManyToMany` ou relações reversas em listagens.
- **Segurança Transacional com Tarefas Assíncronas:** Nunca dispare tarefas Celery diretamente dentro de um bloco atômico antes do commit. Use sempre:
  `transaction.on_commit(lambda: process_order_task.delay(order_id=order.id))`
- **Precisão Financeira:** Valores monetários devem usar exclusivamente `models.DecimalField(max_digits=14, decimal_places=2)`. Nunca utilize `FloatField` para dinheiro.
- **Identificadores Públicos:** Mantenha `BigAutoField` como chave primária interna para performance de índices e exponha um `UUIDField` (único e indexado) nas rotas públicas da API para evitar enumeração de recursos.
- **Migrações Zero-Downtime:** Ao adicionar campos obrigatórios em tabelas existentes, crie primeiro como `null=True`, faça o backfill dos dados e só aplique `null=False` em uma migração posterior.

---

## 5. Segurança e Configuração (12-Factor App)
- **Settings Segmentados:** Configurações ficam em `config/settings/` (`base.py`, `local.py`, `test.py`, `production.py`), lendo variáveis de ambiente via `django-environ` ou `pydantic-settings`.
- **Modelo de Usuário:** Utilize sempre `settings.AUTH_USER_MODEL` (ou `get_user_model()`) em chaves estrangeiras e referências ao usuário.
- **Controle de Acesso:** Toda view/endpoint deve declarar explicitamente `permission_classes` (ou equivalente). Nunca dependa de `AllowAny` sem justificativa documentada.
- **Sanitização:** Nunca utilize `mark_safe()`, SQL bruto via f-strings (`raw(f"...")`) ou `extra()`. Use queries parametrizadas do ORM.

---

## 6. Padrões de Testes
- Escreva testes exclusivamente com **`pytest`** e **`pytest-django`** (não crie novas classes herdando de `unittest.TestCase`).
- Utilize **`factory_boy`** (`tests/factories.py`) para massa de dados; não utilize fixtures estáticas em JSON/YAML.
- Todo novo *service* exige testes cobrindo: caso de sucesso, falhas de validação/regras de negócio e rollback transacional quando aplicável.
- Isole chamadas externas (gateways de pagamento, APIs de terceiros, envio de e-mail) com `pytest-mock` ou `responses`.

---

## 7. Restrições e Guardrails
- **NUNCA** edite ou apague arquivos de migração já mesclados/aplicados em `*/migrations/`.
- **NUNCA** leia, modifique ou exponha arquivos `.env` ou segredos de infraestrutura.
- **NUNCA** inicie servidores de desenvolvimento bloqueantes (`python manage.py runserver` ou `celery worker`) em sessões de terminal do agente.
- **NUNCA** adicione novas dependências externas no `pyproject.toml` sem verificar se o próprio Django ou a biblioteca padrão já resolvem o problema.
- **NUNCA** realize um commit sem utilizar a padronização do gitmoji.
- **NUNCA** faça commit ou merge sem autorização explícita do usuário para a operação.
- Antes de criar um commit, confira o autor e o committer com `git var GIT_AUTHOR_IDENT` e `git var GIT_COMMITTER_IDENT`. Ambos devem usar o nome do usuário e um e-mail vinculado à conta dele no GitHub. Nunca atribua autoria, coautoria (`Co-authored-by`) ou o papel de committer ao Codex.
- Para executar `git pull` com autenticação ou abrir um pull request, use exclusivamente a conta GitHub do usuário. Se o pull puder criar um commit de merge, confira também a identidade Git antes de executá-lo. Se a identidade necessária estiver ausente ou for a do Codex, interrompa a operação.

## 8. Diretrizes de UI/UX e Integração com Stitch MCP

Ao gerar ou sincronizar interfaces a partir do servidor MCP `stitch`:

1. **Tokens antes de telas:** Extraia primeiro o design system (`get_project`, `list_design_systems`) e mapeie cores, tipografia e espaçamentos para variáveis CSS ou para o tema do Tailwind antes de gerar componentes.
2. **Importação incremental (higiene de contexto):** Nunca busque múltiplas telas (`get_screen`) em uma única chamada. Importe e implemente uma tela ou fluxo por vez para preservar a janela de contexto.
3. **Decomposição de componentes:** Não gere arquivos monolíticos com HTML/CSS bruto copiado do Stitch. Quebre cada tela em componentes pequenos e reutilizáveis (botões, cards, inputs, modais) seguindo a estrutura de pastas do projeto.
4. **Separação entre visual e regra de negócio:** Trate o retorno do Stitch estritamente como camada de apresentação. Isole chamadas de API, gerenciamento de estado, autenticação e tratamento de erros em hooks, serviços ou controladores próprios da aplicação.