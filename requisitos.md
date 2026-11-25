# Projeto Arboriza — Especificação de Requisitos

## 1. Visão Geral

* **Nome do Projeto:** Arboriza
* **Objetivo:** Desenvolvimento de aplicação responsável por catalogar árvores do município de Lagarto.
* **Problema:** Hoje há uma lacuna no catálogo de árvores do município de Lagarto. Ter controle de árvores pode trazer transparência e preservação do meio ambiente.

---

## 2. Regras de Negócio

* **RN01 — Consulta Pública:** O público deve ter acesso a todas as árvores catalogadas na área pública do sistema.
* **RN02 — Comentários Públicos:** O público deve poder realizar comentários nas páginas das árvores.
* **RN03 — Registro de Denúncias:** O público deve poder realizar denúncias acerca de irregularidades ambientais, sendo necessário efetuar um cadastro simples para registrá-las.
* **RN04 — Dados do Cadastro Simples:** O cidadão que desejar realizar o cadastro simples deve informar e-mail, CPF e número de telefone.
* **RN05 — Hierarquia de Acesso:** O sistema deve possuir controle de acesso hierárquico dividido em três perfis: **Administrador**, **Técnico** e **Público**.
* **RN06 — Página Única por Árvore:** Para cada árvore catalogada deve existir uma página pública única e exclusiva.
* **RN07 — Identificador Único e Geolocalização:** Cada árvore catalogada deve possuir um código identificador único no sistema e coordenadas geográficas (latitude e longitude) obrigatórias, impedindo o cadastro duplicado de dois espécimes nas mesmas coordenadas exatas.
* **RN08 — Informações Mínimas da Árvore:** O cadastro de cada árvore deve conter, obrigatoriamente, espécie (nome popular e científico), porte estimado, estado fitossanitário (Saudável, Em Tratamento, Risco de Queda ou Suprimida), endereço/bairro de referência em Lagarto e ao menos uma fotografia atualizada.
* **RN09 — Permissões do Perfil Técnico:** Usuários com perfil Técnico têm permissão para cadastrar novas árvores, editar dados botânicos e fitossanitários, registrar manutenções e emitir pareceres em denúncias, não podendo gerenciar contas de outros técnicos ou administradores.
* **RN10 — Permissões do Perfil Administrador:** Usuários com perfil Administrador possuem acesso integral ao sistema, sendo os únicos autorizados a criar, editar ou desativar contas de Técnico e Administrador, configurar parâmetros do sistema e moderar conteúdos públicos.
* **RN11 — Validação e Unicidade do Cadastro Público:** No cadastro simples do público, o sistema deve validar o formato e o dígito verificador do CPF, permitindo apenas um cadastro ativo por CPF e por e-mail para evitar perfis falsos ou envio automatizado de registros.
* **RN12 — Vínculo e Evidências da Denúncia:** Toda denúncia registrada pelo público deve estar associada a uma árvore já catalogada (ou a um ponto marcado no mapa caso o espécime ainda não conste no catálogo), exigindo descrição detalhada e permitindo o anexo de fotografias como evidência.
* **RN13 — Ciclo de Vida das Denúncias:** Toda denúncia deve tramitar por status padronizados (*Aberta*, *Em Análise*, *Vistoria Agendada*, *Concluída* ou *Improcedente*), permitindo ao cidadão acompanhar o andamento e visualizar o parecer final por meio do seu cadastro.
* **RN14 — Tratativa Técnica das Denúncias:** Somente usuários com perfil Técnico ou Administrador podem alterar o status de uma denúncia e registrar o parecer técnico ou as providências executadas no local.
* **RN15 — Autenticação e Moderação de Comentários:** Para realizar comentários na página de uma árvore, o usuário público deve estar autenticado no cadastro simples; os comentários exibem apenas o nome do autor e a data de envio, podendo ser ocultados pelo Administrador em caso de conteúdo ofensivo, spam ou desinformação.
* **RN16 — Sigilo e Proteção de Dados Pessoais (LGPD):** Os dados pessoais coletados no cadastro simples (CPF, e-mail e telefone) são estritamente confidenciais, nunca exibidos na área pública e acessíveis apenas aos perfis autorizados para fins de auditoria, prevenção a fraudes e retorno oficial sobre denúncias.
* **RN17 — Histórico de Intervenções e Preservação de Registro:** Toda ação realizada em uma árvore (poda, tratamento fitossanitário, transplante ou supressão) deve ser registrada em uma linha do tempo na sua página única; em caso de corte ou queda, o registro não é apagado, passando apenas ao status *Suprimida* para manter o histórico ambiental do município.
* **RN18 — Consulta por Filtros e Mapa Interativo:** A área pública deve disponibilizar a visualização das árvores tanto em lista (com busca e filtros por bairro, espécie e estado fitossanitário) quanto em mapa interativo georreferenciado do município de Lagarto.
* **RN19 — Geração de QR Code por Árvore:** O sistema deve gerar automaticamente um QR Code exclusivo vinculado à URL da página única de cada árvore catalogada, viabilizando a instalação de placas físicas de identificação para consulta rápida pela população.
* **RN20 — Rastreabilidade e Logs de Auditoria:** Todas as operações críticas realizadas por Técnicos e Administradores (cadastro ou edição de árvores, alteração de status de denúncias, moderação de comentários e gestão de usuários) devem ser gravadas em log de auditoria contendo usuário responsável, data, hora e alteração efetuada.

---

## 3. Requisitos Funcionais

### 3.1. Gestão de Árvores e Catálogo Botânico

* **RF01:** Técnico e Administrador devem poder criar árvores no catálogo do município de Lagarto.
* **RF02:** Técnico e Administrador devem realizar a recuperação de senha através do e-mail cadastrado com envio de link de verificação.
* **RF03:** Para cada árvore deve existir um contador de acesso global que contabilize as visualizações da sua página pública.
* **RF04:** O sistema deve gerar automaticamente um código identificador único para cada árvore catalogada.
* **RF05:** Técnico e Administrador devem poder preencher e editar os dados obrigatórios da árvore: nome popular, nome científico, porte estimado, estado fitossanitário (*Saudável*, *Em Tratamento*, *Risco de Queda* ou *Suprimida*), endereço/bairro de referência e coordenadas geográficas (latitude e longitude).
* **RF06:** O sistema deve validar as coordenadas geográficas no cadastro e impedir o registro duplicado de duas árvores nas mesmas coordenadas exatas.
* **RF07:** O sistema deve exigir o envio de ao menos uma fotografia atualizada no cadastro da árvore, permitindo adicionar ou substituir fotos posteriormente.
* **RF08:** Técnico e Administrador devem poder editar dados botânicos, fitossanitários e de localização de árvores já existentes.
* **RF09:** O sistema deve impedir a exclusão física (definitiva) de registros de árvores, permitindo apenas a alteração do estado fitossanitário para *Suprimida* em casos de corte ou queda.
* **RF10:** Técnico e Administrador devem poder registrar intervenções na linha do tempo de cada árvore (poda, tratamento fitossanitário, transplante ou supressão), informando tipo de ação, data, parecer técnico e fotografias opcionais.
* **RF11:** O sistema deve gerar automaticamente um QR Code exclusivo vinculado à URL da página única de cada árvore catalogada, permitindo sua visualização e download para impressão de placas físicas.

### 3.2. Área Pública, Busca e Mapa Interativo

* **RF12:** O sistema deve disponibilizar uma página pública única e exclusiva para cada árvore catalogada, acessível sem necessidade de login.
* **RF13:** A página única de cada árvore deve exibir identificador, espécie (popular e científica), porte, estado fitossanitário atual, bairro/endereço, localização no mapa, galeria de fotos, linha do tempo de intervenções, contador de acessos e área de comentários.
* **RF14:** O público deve poder visualizar todas as árvores catalogadas em uma listagem paginada na área pública.
* **RF15:** O público deve poder buscar árvores por palavra-chave (código identificador, nome popular, nome científico ou endereço) e filtrar os resultados por bairro de Lagarto, espécie e estado fitossanitário.
* **RF16:** O sistema deve disponibilizar um mapa interativo georreferenciado do município de Lagarto exibindo os marcadores das árvores catalogadas, diferenciados visualmente por estado fitossanitário.
* **RF17:** Ao clicar em um marcador no mapa interativo, o público deve visualizar um cartão resumido da árvore com foto principal, espécie, status e acesso direto à sua página única.
* **RF18:** O público deve poder acessar diretamente a página única de uma árvore ao escanear seu QR Code físico em dispositivos móveis.

### 3.3. Cadastro Simples e Autenticação do Público

* **RF19:** O público deve poder realizar cadastro simples informando nome completo, CPF, e-mail, número de telefone e senha.
* **RF20:** O sistema deve validar o formato e os dígitos verificadores do CPF informado no cadastro simples.
* **RF21:** O sistema deve impedir a criação de mais de um cadastro ativo com o mesmo CPF ou o mesmo e-mail.
* **RF22:** O público cadastrado deve poder autenticar-se no sistema com suas credenciais para comentar em árvores e registrar ou acompanhar denúncias.
* **RF23:** O público cadastrado deve poder recuperar sua senha de acesso por meio de link de verificação enviado ao e-mail cadastrado.
* **RF24:** O público autenticado deve poder visualizar e atualizar seu número de telefone e senha em seu perfil, mantendo CPF e e-mail protegidos contra alterações sem validação.
* **RF25:** O sistema deve ocultar os dados pessoais do cidadão (CPF, e-mail e telefone) em toda a área pública, exibindo-os apenas aos perfis autorizados conforme a LGPD.

### 3.4. Comentários e Moderação

* **RF26:** O público autenticado deve poder publicar comentários na página única de qualquer árvore catalogada.
* **RF27:** O sistema deve exibir publicamente em cada comentário apenas o nome do autor, a data/hora de publicação e o texto enviado.
* **RF28:** O público autenticado deve poder editar ou excluir os seus próprios comentários.
* **RF29:** O Administrador deve poder listar os comentários publicados e ocultar aqueles que contenham conteúdo ofensivo, spam ou desinformação, registrando o motivo da moderação.
* **RF30:** O sistema deve manter os comentários ocultados armazenados no banco de dados para fins de auditoria, removendo-os apenas da exibição pública.

### 3.5. Gestão e Tratativa de Denúncias

* **RF31:** O público autenticado deve poder registrar denúncias de irregularidades ambientais (poda ilegal, supressão não autorizada, maus-tratos ou risco de queda) vinculadas a uma árvore já catalogada.
* **RF32:** O público autenticado deve poder registrar uma denúncia marcando um ponto geográfico no mapa de Lagarto quando a irregularidade envolver uma árvore ainda não catalogada.
* **RF33:** O formulário de denúncia deve exigir descrição detalhada da ocorrência e permitir o anexo de fotografias como evidência.
* **RF34:** O sistema deve gerar um número de protocolo único para cada denúncia enviada.
* **RF35:** O público autenticado deve poder consultar a lista de suas próprias denúncias, acompanhando a evolução de status e o parecer técnico final.
* **RF36:** Técnico e Administrador devem poder listar, filtrar (por status, bairro, data ou árvore vinculada) e visualizar os detalhes e anexos de todas as denúncias registradas.
* **RF37:** Técnico e Administrador devem poder atualizar o status de uma denúncia conforme o fluxo: *Aberta*, *Em Análise*, *Vistoria Agendada*, *Concluída* ou *Improcedente*.
* **RF38:** Técnico e Administrador devem poder registrar pareceres técnicos, observações de vistoria e fotos das providências executadas em cada denúncia.
* **RF39:** O sistema deve notificar o cidadão denunciante (por e-mail e no painel do usuário) sempre que houver mudança de status ou registro de parecer na sua denúncia.

### 3.6. Controle de Acesso, Perfis e Administração

* **RF40:** O sistema deve controlar as permissões de acesso de acordo com a hierarquia de perfis: **Administrador**, **Técnico** e **Público**.
* **RF41:** Técnico e Administrador devem autenticar-se na área restrita por meio de e-mail e senha individuais.
* **RF42:** O Administrador deve poder cadastrar novas contas de usuários com perfil Técnico ou Administrador, informando nome, e-mail, cargo/matrícula e nível de acesso.
* **RF43:** O Administrador deve poder editar dados cadastrais, alterar perfis e ativar ou desativar contas de Técnicos e Administradores.
* **RF44:** O sistema deve impedir que usuários com perfil Técnico criem, editem ou desativem contas de outros Técnicos ou Administradores.
* **RF45:** O Administrador deve poder cadastrar e gerenciar parâmetros auxiliares do sistema, incluindo catálogo de espécies botânicas, bairros/povoados oficiais de Lagarto e categorias de denúncia.

### 3.7. Relatórios, Auditoria e Transparência

* **RF46:** O sistema deve registrar logs de auditoria para todas as operações críticas executadas por Técnicos e Administradores (cadastro/edição de árvores, intervenções, alteração de status de denúncias, moderação de comentários e gestão de usuários), armazenando usuário responsável, data, hora e alteração realizada.
* **RF47:** O Administrador deve poder consultar e filtrar os logs de auditoria por usuário, tipo de ação e período.
* **RF48:** Técnico e Administrador devem poder visualizar um painel gerencial (*dashboard*) com indicadores do município: total de árvores catalogadas, distribuição por bairro e estado fitossanitário, denúncias por status e árvores mais acessadas.
* **RF49:** Técnico e Administrador devem poder exportar relatórios filtrados do catálogo de árvores e das denúncias em formatos CSV e PDF.
* **RF50:** O sistema deve exibir na área pública um painel de transparência ambiental com estatísticas consolidadas sobre a arborização de Lagarto (quantidade de árvores por bairro, espécies predominantes e taxa de resolução de denúncias).

---

## 4. Requisitos Não Funcionais

### 4.1. Segurança e Privacidade (LGPD)

* **RNF01:** Todo o tráfego de dados entre os clientes (web e mobile) e os servidores do sistema deve ser criptografado utilizando protocolo HTTPS com TLS 1.2 ou superior.
* **RNF02:** As senhas de todos os perfis (Público, Técnico e Administrador) devem ser armazenadas exclusivamente por meio de algoritmos de hash criptográfico forte e com *salt* (como Argon2id ou bcrypt), nunca em texto plano.
* **RNF03:** O sistema deve operar em conformidade com a Lei Geral de Proteção de Dados (LGPD — Lei nº 13.709/2018), garantindo criptografia ou mascaramento em repouso para dados pessoais sensíveis (CPF, e-mail e telefone) e restrição estrita de acesso por perfil.
* **RNF04:** A aplicação deve implementar controle de acesso baseado em papéis (RBAC) validado no lado do servidor (*backend*) em todas as requisições, além de proteção ativa contra vulnerabilidades críticas do padrão OWASP Top 10 (SQL Injection, XSS, CSRF e quebra de controle de acesso).

### 4.2. Desempenho e Escalabilidade

* **RNF05:** As páginas públicas de consulta (listagem de árvores, painel de transparência e página única acessada via QR Code) devem carregar em no máximo 2 segundos em conexões móveis 4G padrão.
* **RNF06:** O mapa interativo do município de Lagarto deve suportar a exibição simultânea de pelo menos 10.000 árvores catalogadas utilizando técnicas de agrupamento (*clustering*) de marcadores, mantendo a navegação fluida e sem travamentos.
* **RNF07:** O sistema deve processar, redimensionar e comprimir automaticamente as fotografias enviadas no cadastro de árvores e nas denúncias (convertendo-as para formatos otimizados como WebP), aceitando arquivos originais de até 5 MB por imagem.
* **RNF08:** A atualização do contador de acessos global de cada árvore deve ocorrer de forma assíncrona ou em cache para não degradar o tempo de carregamento da página, aplicando controle básico de sessão/IP para evitar contagem duplicada por recarregamentos sucessivos.

### 4.3. Usabilidade e Acessibilidade

* **RNF09:** A interface deve seguir o conceito *Mobile-First* e design responsivo, adaptando-se automaticamente a smartphones, tablets e desktops tanto para cidadãos em consulta pública quanto para técnicos em vistoria de campo.
* **RNF10:** O portal público deve atender às diretrizes de acessibilidade digital WCAG 2.1 nível AA e ao Modelo de Acessibilidade em Governo Eletrônico (eMAG), assegurando contraste adequado de cores, navegação por teclado e textos alternativos em imagens e ícones.
* **RNF11:** Os fluxos de cadastro simples e de abertura de denúncia pelo cidadão devem ser concluídos em no máximo 3 etapas claras, com validação imediata dos campos e mensagens de erro objetivas.
* **RNF12:** Nos formulários de cadastro de árvore e de registro de denúncia em dispositivos móveis, o sistema deve permitir a captura automática das coordenadas geográficas via GPS do aparelho (mediante autorização do usuário), além da seleção manual no mapa.

### 4.4. Disponibilidade, Confiabilidade e Backup

* **RNF13:** O sistema deve garantir disponibilidade mínima (SLA) de 99,5% ao mês para a área pública e para o redirecionamento das páginas únicas vinculadas aos QR Codes instalados nas árvores.
* **RNF14:** Devem ser executados backups automatizados diários (incrementais) e semanais (completos) do banco de dados e do armazenamento de mídias, com cópias replicadas fora do servidor principal e retenção mínima de 30 dias.
* **RNF15:** A infraestrutura do sistema deve assegurar um Objetivo de Ponto de Recuperação (RPO) máximo de 24 horas e um Objetivo de Tempo de Recuperação (RTO) máximo de 4 horas em caso de falha grave.
* **RNF16:** Os logs de auditoria das ações administrativas e técnicas devem ser imutáveis (apenas inserção, sem permissão de edição ou exclusão via interface) e retidos por no mínimo 5 anos.

### 4.5. Compatibilidade, Interoperabilidade e Manutenibilidade

* **RNF17:** A aplicação web deve funcionar integralmente nas duas últimas versões estáveis dos principais navegadores desktop e móveis (Google Chrome, Mozilla Firefox, Apple Safari e Microsoft Edge), sem exigir instalação de plugins ou extensões.
* **RNF18:** Os dados georreferenciados das árvores e denúncias devem utilizar o sistema de coordenadas padrão WGS 84 (EPSG:4326) e suportar intercâmbio no formato aberto GeoJSON para integração com bases cartográficas e serviços de mapas (como OpenStreetMap).
* **RNF19:** Os relatórios exportados devem seguir padrões abertos (CSV com codificação UTF-8 e PDF), e os QR Codes gerados devem ser disponibilizados em formato vetorial (SVG) e matricial de alta resolução (PNG) adequados para impressão em placas externas.
* **RNF20:** O código-fonte deve ser estruturado de forma modular, documentado e acompanhado de testes automatizados para as regras críticas de negócio (validação de CPF, unicidade de coordenadas, controle de acesso e ciclo de status de denúncias), facilitando a manutenção e futuras integrações com sistemas da Prefeitura Municipal de Lagarto.
