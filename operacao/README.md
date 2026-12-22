# Homologação e operação

## Repetir o ensaio da etapa 5

Use um projeto Compose de homologação com banco próprio, dados fictícios e o mesmo perfil HTTPS de produção. Para a suíte Django, siga os comandos de verificação do projeto. Com `pdftotext` e `zbarimg` instalados no ambiente de testes, a suíte também lê o conteúdo do PDF e decodifica o QR em PNG. [Configuração e testes](../README.md)

O teste `tests/test_homologacao.py` gera 10.000 árvores no banco temporário do pytest e verifica o GeoJSON, a ordem longitude/latitude, o processamento de fotos e a privacidade. Para repetir o ensaio visual, use um portal de homologação com pelo menos 10.000 árvores persistidas e o UUID de uma ficha publicada. No computador do ensaio, instale o Playwright e o axe-core em uma pasta de ferramentas. Use um certificado aceito pelos navegadores.

```bash
npm install --prefix /tmp/arboriza-navegadores playwright@1.64.1 axe-core@4.14.1
/tmp/arboriza-navegadores/node_modules/.bin/playwright install --with-deps chromium firefox webkit
NODE_PATH=/tmp/arboriza-navegadores/node_modules node operacao/navegadores.cjs https://dominio-de-homologacao UUID-DA-ARVORE
```

O roteiro abre catálogo, transparência, ficha, mapa e cadastro em três larguras. Verifica o agrupamento dos pontos, o zoom, erros JavaScript, rolagem horizontal e as regras WCAG 2.1 A/AA automatizáveis. No Chromium, mede três navegações com cache frio por rota, em 4G simulado com 4 Mbit/s de download, 1 Mbit/s de upload e latência de 80 ms. A medição usa o fim do evento `load`. Para uma CA de laboratório em `https://localhost`, a opção `ARBORIZA_CA_LOCAL=1` permite repetir o ensaio funcional após validar o certificado separadamente.

## Backup do banco, das mídias e da auditoria

O serviço opcional `backup` tira um snapshot lógico consistente com `pg_dump` e inclui o volume dos anexos históricos, montado somente para leitura. As fotos atuais estão no banco. Durante uma migração que altere anexos históricos, faça a cópia depois de concluir a escrita. O Duplicity mantém cadeias criptografadas independentes no volume `copias` e no diretório de réplica. Faz a primeira cópia completa, renova a completa a cada sete dias e grava deltas entre elas. Conserva pelo menos 31 dias e preserva as completas necessárias para restaurar incrementais. A tabela de auditoria permanece na base sem expurgo e tem sua própria cadeia de arquivo, retida por seis anos. [Manual do Duplicity](https://duplicity.gitlab.io/stable/duplicity.1.html)

1. No host de produção, monte um armazenamento de outro servidor em `/mnt/arboriza-replica` e permita gravação pelo serviço. Use um diretório exclusivo da instalação. Disponibilize `ARBORIZA_REPLICA_DIR` com esse caminho e `ARBORIZA_BACKUP_PASSPHRASE` com uma senha independente no ambiente de produção. Guarde a senha de backup e as chaves originais do Django e dos dados pessoais fora do host.
2. Na raiz do projeto, construa a imagem de backup e execute uma primeira cópia. Confira a conclusão das duas cadeias nos dois destinos.
3. As unidades fornecidas usam o checkout `/srv/arboriza-lagarto`, o projeto `arboriza-producao` e a montagem `/mnt/arboriza-replica`. Ajuste esses caminhos ao servidor. O temporizador executa às 02h e 14h no fuso do host e recupera uma execução perdida ao reiniciar. A unidade exige que a réplica esteja montada.

```bash
copia=(docker compose --env-file .env.production -p arboriza-producao -f compose.yaml -f compose.production.yaml -f compose.backup.yaml)
"${copia[@]}" build backup
mountpoint -q /mnt/arboriza-replica && "${copia[@]}" run --rm -T backup
sudo install -m 0644 operacao/systemd/arboriza-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now arboriza-backup.timer
systemctl list-timers arboriza-backup.timer
journalctl -u arboriza-backup.service
```

Monitore falhas da unidade e a idade da última cópia **na réplica**. Uma janela de 12 horas deixa margem para repetir uma cópia que falhou antes do limite de 24 horas. As chaves usadas em `.env.production` precisam estar disponíveis independentemente da recuperação do disco principal.

### Ensaiar restauração

Use um **host ou projeto de recuperação com volumes vazios**, a versão correspondente do código, as credenciais do banco, as chaves originais de criptografia e acesso à réplica. O comando `restaurar` extrai a última cópia. Um segundo argumento escolhe o ponto no tempo aceito pelo Duplicity. O diretório de extração deve estar vazio. Inicie somente o PostgreSQL até terminar a importação.

```bash
rec=(docker compose --env-file .env.production -p arboriza-restauro -f compose.yaml -f compose.production.yaml -f compose.backup.yaml)
destino=$(mktemp -d)
"${rec[@]}" pull web
"${rec[@]}" build backup
"${rec[@]}" run --rm -T --no-deps -v "$destino:/restauro" backup restaurar
"${rec[@]}" up -d --wait db
sudo cat "$destino/banco.dump" | "${rec[@]}" exec -T db pg_restore --exit-on-error --single-transaction -U arboriza_owner -d arboriza
"${rec[@]}" run --rm -T --no-deps --user 0 -v "$destino/anexos:/copia:ro" --entrypoint sh web -ec 'test -z "$(ls -A /dados/anexos)" && cp -a /copia/. /dados/anexos/'
"${rec[@]}" up -d
"${rec[@]}" logs migrate
```

Valide login, contagem de árvores, foto de ficha, anexo privado, última alteração conhecida e permissões de auditoria. Registre a idade do snapshot na hora da falha simulada (RPO) e o tempo até a aplicação voltar a servir esses dados (RTO). Para extrair apenas o arquivo histórico de auditoria, monte outro diretório vazio em `/restauro` e use `--entrypoint duplicity backup restore file:///replica/auditoria /restauro` no mesmo comando de extração.

## Disponibilidade mensal

Instale `disponibilidade.py` em um observador **externo ao servidor** com Python 3.11+ e um diretório persistente gravável. A cada minuto ele consulta via HTTPS o catálogo e a URL de uma placa real com `HEAD`, preservando o contador de visitas. Registra os dois resultados em SQLite. O relatório usa todos os minutos do mês UTC, mostra falhas e lacunas por rota e retorna código de saída 1 se qualquer rota ficar abaixo de 99,5%.

Exemplo de crontab do observador, após substituir o domínio e o UUID da placa e criar `/var/lib/arboriza` para o usuário da sonda. O segundo agendamento emite o resultado do mês encerrado.

```cron
* * * * * /usr/bin/python3 /srv/arboriza-lagarto/operacao/disponibilidade.py /var/lib/arboriza/sonda.sqlite coletar https://arboriza.exemplo.org UUID-DA-PLACA
5 4 1 * * /usr/bin/python3 /srv/arboriza-lagarto/operacao/disponibilidade.py /var/lib/arboriza/sonda.sqlite relatorio "$(date -u -d 'last month' +\%Y-\%m)"
```

Para emitir o relatório de um mês encerrado, execute `python3 operacao/disponibilidade.py /var/lib/arboriza/sonda.sqlite relatorio 2026-11`. Acompanhe também a execução do observador e use um arquivo SQLite próprio por instalação.

## Resultado do ensaio de 27/11/2026

Ambiente descartável em Linux com as configurações de produção do Django, Caddy com CA local, PostgreSQL 16.16, Redis e worker Celery. A massa incluiu 10.000 árvores sintéticas, uma espécie, um bairro e 25 fotos WebP de teste. A suíte terminou com **45 testes aprovados**. Ruff, formatação, mypy, migrações e a verificação de implantação passaram. Os números abaixo servem para comparação em ensaios futuros.

| Requisitos | Evidência obtida |
|---|---|
| RNF01–04 | O cliente validou o certificado da CA do ensaio e negociou TLS 1.2 e 1.3. O servidor recusou 1.0 e 1.1. A suíte conferiu Argon2id com sais independentes, campos pessoais cifrados no PostgreSQL, respostas públicas, CSRF, escape de comentários e restrições de perfil e titularidade. A revisão dos seletores confirmou filtros do ORM. |
| RNF05–08 | Em três navegações frias por rota no Chromium, os maiores tempos de carregamento em 4G simulado foram **409 ms** no catálogo, **401 ms** na transparência e **864 ms** na ficha. O roteiro contou os 10.000 marcadores no agrupamento e confirmou a mudança de nível no primeiro clique de zoom. O GeoJSON passou de 2.706.918 para 292.569 bytes com gzip. A suíte verificou entrada de 5 MiB e recusa de um byte excedente, conversão e redimensionamento WebP, recargas, IPs distintos e consolidação após o commit. |
| RNF09–12 | Catálogo, transparência, ficha, mapa e cadastro foram abertos em 390, 768 e 1440 px nos motores Chromium, Firefox e WebKit. O roteiro conferiu a largura do conteúdo e erros JavaScript. O axe-core não apontou violações nas regras WCAG 2.1 A/AA executadas nas cinco telas em 390 px. No navegador, o teclado alcançou o conteúdo principal e os dois formulários de campo aceitaram GPS simulado e seleção manual após recusa. O cidadão enviou a denúncia em um formulário e voltou ao painel. |
| RNF13–16 | A sonda registrou as duas rotas via HTTPS. O cálculo mensal foi verificado no limite de 99,5%, com falha e com minuto ausente. Duas cadeias criptografadas receberam uma completa e uma incremental. A restauração partiu apenas da cadeia de réplica para um segundo PostgreSQL vazio. Em **10 s**, a aplicação leu 10.000 árvores, foto, arquivo privado, conta e registro de auditoria. O bairro e o anexo criados depois da completa foram recuperados. O snapshot tinha cerca de dois minutos na partida do banco recuperado. O teste de permissões conferiu leitura e inserção e a recusa de atualização, exclusão e truncamento do log pelo papel de aplicação. |
| RNF17–20 | No Linux, catálogo, transparência, ficha e mapa com agrupamento abriram no Chrome for Testing 157.0.8103.78 e 158.0.8127.88, no Edge 157.0.4341.60 e 158.0.4370.45 e no Firefox oficial 160.0.1 e 161.0. O ensaio em três larguras também usou WebKit 27.2. Foram conferidos GeoJSON WGS 84 com coordenadas conhecidas, CSV UTF-8, conteúdo PDF, ZIP offline e destino HTTPS dos QR em PNG e SVG (rasterizado sobre fundo branco para leitura digital). |

**Aceite em campo e em produção.** Permanecem para conferência as duas versões do Safari nos dispositivos Apple, os navegadores móveis reais, leitor de tela e avaliação manual completa WCAG/eMAG, GPS e 4G em campo e a leitura de uma placa impressa. A réplica do ensaio usou um caminho separado no mesmo host. A disponibilidade mensal, a réplica em outro servidor, o RPO/RTO com volume real e a retenção operacional dependem da instalação e do histórico de produção. [WCAG 2.1](https://www.w3.org/TR/WCAG21/) · [Modelo eMAG](https://emag.governoeletronico.gov.br/)
