# Deploy do Arboriza Lagarto em produção com Docker Compose

O Compose de produção consulta o **GitHub Container Registry (GHCR)** a cada deploy e baixa a imagem `ghcr.io/preflagarto/arboriza-lagarto:latest`. Essa tag acompanha a maior versão estável publicada. A combinação `compose.yaml` + `compose.production.yaml` usa a mesma imagem em `web`, `worker`, `migrate` e no importador opcional. PostgreSQL, Redis e Caddy usam as imagens `postgres:16-alpine`, `redis:7-alpine` e `caddy:2-alpine` do Docker Hub.

## 1. Preparar o servidor

- Disponibilize Git, Bash, Docker Engine em execução e o plugin `docker compose`. Use um Compose com suporte a `!reset` e um servidor compatível com a imagem publicada para Linux/AMD64.
- Aponte o DNS do domínio público para o servidor. Libere TCP 80 e 443 até o Caddy e reserve essas portas para ele. O Caddy obtém o certificado HTTPS, serve `/static/` e encaminha o portal ao Gunicorn. Banco, Redis e Gunicorn ficam na rede interna do Compose.
- Use um checkout que contenha o Compose atualizado. O servidor lê o Caddyfile e o SQL de inicialização do repositório. Na primeira implantação deste fluxo, aguarde o sucesso do workflow **ci/latest** no GitHub Actions. Ele cria a tag para a release estável existente assim que a alteração entra em `main`.

Em uma instalação nova, execute os comandos abaixo em Bash.

```bash
git clone https://github.com/preflagarto/arboriza-lagarto.git
cd arboriza-lagarto
docker compose version
docker info >/dev/null
(umask 077 && cp -n .env.production.example .env.production)
```

## 2. Configurar o ambiente

Edite `.env.production` no servidor. Se uma senha ou chave contiver um cifrão literal, coloque o valor inteiro entre aspas simples. Por exemplo, `EMAIL_HOST_PASSWORD='exemplo$o_y'` preserva o trecho `$o_y`. Sem aspas ou com aspas duplas, o Compose tenta expandir esse trecho como variável. Guarde uma cópia protegida das credenciais e chaves fora do host para recuperação.

| Variável | Valor de produção |
| --- | --- |
| `ARBORIZA_DOMINIO` | Nome público, como `arboriza.exemplo.org`, sem protocolo ou caminho. O Compose deriva o host permitido e a origem HTTPS usada nos links e QR Codes. |
| `ARBORIZA_OWNER_DB_PASSWORD`, `ARBORIZA_APP_DB_PASSWORD` | Duas senhas aleatórias distintas. O proprietário executa as migrações e o papel de aplicação atende ao portal e ao worker. Em um banco já inicializado, a troca de senha exige atualizar também o papel correspondente no PostgreSQL. |
| `DJANGO_SECRET_KEY`, `ARBORIZA_INDICE_KEY` | Gere um segredo independente para cada campo. Preserve os valores nas atualizações e restaurações. |
| `ARBORIZA_DADOS_KEY` | Chave Fernet de 32 bytes em Base64 URL-safe. Preserve a chave original para ler os dados pessoais já gravados. |
| `EMAIL_HOST`, `DEFAULT_FROM_EMAIL` | Ambos obrigatórios. Preencha o primeiro com o hostname do SMTP e o segundo com um endereço de remetente autorizado pelo provedor. Campos vazios impedem até o `pull`. |
| `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Os padrões são porta 587 e TLS habilitado. Ajuste ao provedor e preencha usuário e senha se o SMTP exigir autenticação. |

Se o servidor usava o guia anterior, pode remover a antiga linha `ARBORIZA_IMAGE=...` de `.env.production`. A configuração atual de produção seleciona a imagem diretamente no Compose.

Se tiver Python 3 no host, estes comandos geram valores sem dependências adicionais. Execute o primeiro uma vez para cada senha de banco, para o segredo Django e para o segredo de índice. O segundo gera a chave Fernet.

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

## 3. Implantar

Na raiz do checkout, defina o comando abaixo na sessão Bash. Mantenha o mesmo nome de projeto para reutilizar os volumes. A lista de arquivos exclui o override de desenvolvimento. Variáveis exportadas no shell têm precedência sobre `.env.production`.

```bash
prod=(docker compose --env-file .env.production -p arboriza-producao -f compose.yaml -f compose.production.yaml)
```

Confira se a lista de imagens de `migrate` contém `ghcr.io/preflagarto/arboriza-lagarto:latest`. Se aparecer `arboriza-producao-app:local` ou uma versão fixa, atualize os arquivos de Compose do checkout e repita a validação.

```bash
"${prod[@]}" config --quiet && "${prod[@]}" config --images migrate
```

Se aparecer `required variable ... is missing a value`, corrija o campo indicado em `.env.production`. Se ele já estiver preenchido, confira se uma variável vazia exportada no shell está sobrescrevendo o arquivo. Um aviso `variable is not set` que menciona parte de uma senha indica que o Compose tentou expandi-la. Corrija as aspas e repita a validação até ela terminar sem avisos.

Inicie os serviços. A política `pull_policy: always` consulta o GHCR mesmo quando há uma imagem em cache. O Docker reutiliza as camadas que já estão no servidor. Se o registro responder `manifest unknown` para `latest`, confira o resultado de **ci/latest** no GitHub Actions.

```bash
"${prod[@]}" up -d --no-build
```

## 4. Validar e fazer o primeiro acesso

```bash
"${prod[@]}" ps -a
"${prod[@]}" logs --tail=100 migrate
"${prod[@]}" exec web python manage.py check --deploy
"${prod[@]}" exec worker celery -A config inspect ping
```

Confirme que `db` e `redis` aparecem como saudáveis, que `web`, `worker` e `proxy` estão em execução e que o worker responde `pong`. O estado esperado de `migrate` é **Exited (0)**. Ele aplica as migrações, configura e verifica as permissões de auditoria e coleta os arquivos estáticos. Se terminar com erro, consulte o log desse serviço antes de prosseguir.

Abra o domínio público por HTTPS e confira o catálogo e a folha de estilo. Para testar pelo terminal, substitua o domínio de exemplo pelo configurado. As duas requisições devem retornar HTTP 200 com certificado válido.

```bash
url=https://arboriza.exemplo.org
curl -fsS -o /dev/null -w '%{http_code}\n' "$url/"
curl -fsS -o /dev/null -w '%{http_code}\n' "$url/static/portal/portal.css"
```

Na primeira instalação, gere o código de cadastro da equipe no terminal do servidor.

```bash
"${prod[@]}" exec web python manage.py preparar_administrador
```

Abra o endereço exibido, informe o código e conclua o cadastro. Ele vale 15 minutos e uma nova emissão substitui a anterior. Após criar o primeiro administrador, entre com o e-mail e a senha cadastrados.

## 5. Atualizar, parar e recuperar

1. Antes de atualizar, registre a tag ou commit em uso e o digest da imagem. Faça uma cópia recuperável do banco e dos anexos e preserve as chaves de produção. O serviço opcional de backup tem build próprio e permite manter uma réplica fora do host. [Configuração, agendamento e teste de restauração](../operacao/README.md#backup-do-banco-das-mídias-e-da-auditoria)
2. Atualize os arquivos de operação do checkout se a release os tiver alterado. Repita `"${prod[@]}" up -d --no-build` para buscar a versão estável atual e faça as verificações da seção 4. Os contêineres em execução passam para a nova imagem durante esse deploy.
3. Para diagnosticar falhas, use `"${prod[@]}" logs --tail=100 proxy web worker`. Para um rollback, verifique se o esquema do banco é compatível com a aplicação anterior e use um override de recuperação que fixe `image` no digest registrado para os quatro serviços da aplicação. Caso a recuperação exija os dados anteriores, restaure o backup pré-atualização em volumes separados e valide os dados antes de redirecionar o tráfego. [Procedimento de restauração](../operacao/README.md#ensaiar-restauração)

Para uma parada planejada, use `"${prod[@]}" down`. Para retomar com a versão estável atual, execute `"${prod[@]}" up -d --no-build` com os mesmos arquivos e nome de projeto. **Evite `down -v` em produção**: essa opção remove os volumes do projeto, incluindo o PostgreSQL com as fichas e fotos, os anexos históricos e os certificados do Caddy.
