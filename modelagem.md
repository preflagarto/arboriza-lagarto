# Projeto Arboriza — Modelagem Conceitual e Lógica de Dados (Textual)

Este documento apresenta a modelagem textual completa das entidades, atributos, restrições de integridade e relacionamentos do sistema **Arboriza** (Município de Lagarto/SE), derivada integralmente da especificação contida em [requisitos.md](file:///c:/Users/Vini/OneDrive/Documentos/Projects/arboriza-lagarto/requisitos.md).

---

## 1. Premissas Arquiteturais e Convenções de Modelagem

1. **Forma Normal:** O modelo lógico é estruturado até a **Terceira Forma Normal (3FN)**, eliminando redundâncias, dependências parciais e dependências transitivas, com isolamento de domínios auxiliares (`BAIRRO`, `ESPECIE`, `CATEGORIA_DENUNCIA`).
2. **Estratégia de Identificação:** Todas as entidades utilizam chaves primárias substitutas (*Surrogate Keys*) do tipo `BIGINT` (ou `UUID` caso a arquitetura adote geração distribuída), mantendo identificadores naturais ou de negócio (`codigo_identificador`, `protocolo`, `cpf`, `email`) como chaves candidatas (`UNIQUE`).
3. **Generalização e Especialização de Usuários (RN05, RF40):** Para atender aos três perfis hierárquicos (**Público**, **Técnico** e **Administrador**) sem poluir uma única tabela com colunas nulas mutuamente exclusivas, adota-se o padrão de superclasse **`USUARIO`** (credenciais e estado de autenticação) especializada de forma disjunta e total em **`CIDADAO`** (perfil Público) e **`SERVIDOR`** (perfis Técnico e Administrador).
4. **Precisão Geoespacial (RN07, RF06, RNF18):** Embora tipos de ponto flutuante (`FLOAT` / `DOUBLE PRECISION`) sejam comuns em cálculos espaciais, o requisito de impedir duplicidade nas **mesmas coordenadas exatas** exige comparações determinísticas. Portanto, recomenda-se `DECIMAL(9,6)` (ou `DECIMAL(10,7)`) no padrão **WGS 84 (EPSG:4326)** — que garante precisão submétrica (~0,11 m) sem erros de arredondamento binário — permitindo a aplicação direta de restrição `UNIQUE (latitude, longitude)`. Em motores que operem nativamente com `FLOAT(53)` / `DOUBLE`, deve-se aplicar normalização de casas decimais antes da persistência.
5. **Conformidade com a LGPD (RN16, RF25, RNF03):** Dados pessoais sensíveis (`cpf`, `email`, `telefone`) são armazenados com criptografia em repouso. Para manter a unicidade de `cpf` e `email` sem expor o valor em texto plano, utiliza-se coluna complementar de *hash* determinístico indexado (`cpf_hash`, `email_hash`) para buscas e restrições de unicidade.
6. **Preservação Histórica e Imutabilidade (RN17, RN20, RF09, RF30, RNF16):**
   - Árvores **nunca** sofrem exclusão física (`DELETE`); casos de corte ou queda atualizam `estado_fitossanitario` para `SUPRIMIDA`.
   - Comentários moderados permanecem armazenados (`oculto = TRUE`) para auditoria.
   - Logs de auditoria são estritamente *append-only* (somente inserção).

---

## 2. Entidades e Atributos

### 2.1. Domínio de Autenticação e Controle de Acesso (RBAC)

#### Entidade: `USUARIO`
Superclasse responsável pela identidade de autenticação, controle de acesso baseado em papéis (RBAC) e ciclo de vida da conta para todos os perfis do sistema (**RN05, RF22, RF40, RF41, RNF02, RNF04**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_usuario` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único interno do usuário. |
| `nome_completo` | `VARCHAR` | 150 | `NOT NULL` | Nome civil completo do usuário (exibido nos comentários apenas para perfil Público — RN15, RF27). |
| `email` | `VARCHAR` | 254 | `NOT NULL` | Endereço de e-mail para login e notificações (armazenado criptografado em repouso para LGPD — RNF03). |
| `email_hash` | `CHAR` | 64 | `NOT NULL`, `UNIQUE` (parcial: `ativo = TRUE`) | Hash SHA-256 normalizado do e-mail para validação de unicidade em contas ativas (RN11, RF21). |
| `senha_hash` | `VARCHAR` | 255 | `NOT NULL` | Hash criptográfico forte com *salt* (Argon2id ou bcrypt — RNF02). |
| `perfil` | `ENUM` / `VARCHAR` | 20 | `NOT NULL`, `CHECK` | Papel de acesso: `'PUBLICO'`, `'TECNICO'` ou `'ADMINISTRADOR'` (RN05, RF40). |
| `ativo` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT TRUE` | Indica se a conta está ativa ou desativada (RF43). |
| `ultimo_login_em` | `TIMESTAMP` | — | `NULL` | Data e hora da última autenticação bem-sucedida. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de criação da conta. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última atualização cadastral. |

---

#### Entidade: `CIDADAO`
Especialização de `USUARIO` para o perfil **Público**, armazenando dados pessoais exigidos no cadastro simples para comentários e registro de denúncias (**RN03, RN04, RN11, RN16, RF19, RF20, RF21, RF24, RF25, RNF03**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_usuario` | `BIGINT` | 64 bits | `PK`, `FK (USUARIO.id_usuario)`, `NOT NULL` | Chave primária compartilhada da superclasse (`perfil = 'PUBLICO'`). |
| `cpf` | `VARCHAR` | 255 | `NOT NULL` | CPF do cidadão armazenado criptografado em repouso (LGPD — RNF03), após validação de formato e dígitos verificadores (RF20). |
| `cpf_hash` | `CHAR` | 64 | `NOT NULL`, `UNIQUE` (parcial via `USUARIO.ativo = TRUE`) | Hash determinístico dos 11 dígitos do CPF para garantir apenas um cadastro ativo por CPF (RN11, RF21). |
| `telefone` | `VARCHAR` | 100 | `NOT NULL` | Número de telefone celular/contato criptografado em repouso (RN04, RF19, RF24). |
| `aceite_lgpd_em` | `TIMESTAMP` | — | `NOT NULL` | Registro temporal de ciência/consentimento dos termos de privacidade (LGPD). |

---

#### Entidade: `SERVIDOR`
Especialização de `USUARIO` para os perfis **Técnico** e **Administrador**, contemplando dados funcionais exigidos pela gestão municipal (**RN09, RN10, RF41, RF42, RF43, RF44**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_usuario` | `BIGINT` | 64 bits | `PK`, `FK (USUARIO.id_usuario)`, `NOT NULL` | Chave primária compartilhada da superclasse (`perfil IN ('TECNICO', 'ADMINISTRADOR')`). |
| `matricula` | `VARCHAR` | 30 | `NOT NULL`, `UNIQUE` | Matrícula funcional do servidor na Prefeitura Municipal de Lagarto (RF42). |
| `cargo` | `VARCHAR` | 100 | `NOT NULL` | Cargo ou função técnica/administrativa exercida (RF42). |
| `id_administrador_criador` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NULL` | Identifica o Administrador que criou a conta (RF42, RF44; `NULL` apenas para conta *bootstrap* inicial). |

---

#### Entidade: `TOKEN_RECUPERACAO_SENHA`
Gerencia tokens temporários de uso único enviados por e-mail para redefinição de senha de qualquer perfil (**RF02, RF23**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_token` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único do registro de recuperação. |
| `id_usuario` | `BIGINT` | 64 bits | `FK (USUARIO.id_usuario)`, `NOT NULL` | Usuário solicitante da recuperação de senha. |
| `token_hash` | `CHAR` | 64 | `NOT NULL`, `UNIQUE` | Hash SHA-256 do token enviado no link de verificação (nunca armazenado em texto plano). |
| `expira_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora limite de validade do link de recuperação. |
| `usado_em` | `TIMESTAMP` | — | `NULL` | Data e hora em que o token foi consumido (impede reutilização). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora da solicitação. |

---

### 2.2. Domínio de Parâmetros e Catálogos Auxiliares

#### Entidade: `BAIRRO`
Catálogo oficial de bairros, povoados e localidades do município de Lagarto gerenciado pelo Administrador (**RN08, RN18, RF15, RF36, RF45, RF50**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_bairro` | `INT` | 32 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único do bairro/povoado. |
| `nome` | `VARCHAR` | 100 | `NOT NULL`, `UNIQUE` | Nome oficial do bairro ou povoado de Lagarto. |
| `tipo_localidade` | `ENUM` / `VARCHAR` | 20 | `NOT NULL`, `DEFAULT 'BAIRRO'` | Classificação territorial: `'BAIRRO'`, `'POVOADO'` ou `'ZONA_RURAL'` (RF45). |
| `ativo` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT TRUE` | Indica se a localidade está ativa para novos cadastros. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de inclusão no catálogo. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última alteração. |

---

#### Entidade: `ESPECIE`
Catálogo botânico oficial gerenciado pelo Administrador, padronizando nomes populares e científicos para busca e relatórios (**RN08, RN18, RF05, RF13, RF15, RF45, RF50**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_especie` | `INT` | 32 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da espécie botânica. |
| `nome_popular` | `VARCHAR` | 120 | `NOT NULL` | Nome popular predominante da espécie (RN08, RF05). |
| `nome_cientifico` | `VARCHAR` | 150 | `NOT NULL`, `UNIQUE` | Nomenclatura binomial científica única (RN08, RF05). |
| `familia_botanica` | `VARCHAR` | 100 | `NULL` | Família taxonômica da espécie (informação complementar de catálogo). |
| `nativa` | `BOOLEAN` | 1 bit | `NULL` | Indica se a espécie é nativa da região/bioma ou exótica. |
| `descricao_botanica` | `TEXT` | — | `NULL` | Notas técnicas sobre características da espécie. |
| `ativo` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT TRUE` | Indica se a espécie está habilitada para novos cadastros. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de cadastro. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última alteração. |

---

#### Entidade: `CATEGORIA_DENUNCIA`
Parametrização das categorias de irregularidades ambientais disponíveis para seleção nas denúncias (**RF31, RF45**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_categoria_denuncia` | `INT` | 32 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da categoria. |
| `nome` | `VARCHAR` | 80 | `NOT NULL`, `UNIQUE` | Nome da categoria (ex.: `'Poda Ilegal'`, `'Supressão Não Autorizada'`, `'Maus-tratos'`, `'Risco de Queda'` — RF31). |
| `descricao` | `VARCHAR` | 255 | `NULL` | Orientação exibida ao cidadão no formulário de denúncia. |
| `ativo` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT TRUE` | Permite desativar categorias obsoletas sem afetar denúncias históricas. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de criação. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última alteração. |

---

#### Entidade: `CONDICAO_FITOSSANITARIA`
Catálogo de condições que administradores podem adicionar para classificar árvores e intervenções. A migração inclui os códigos `SAUDAVEL`, `EM_TRATAMENTO`, `RISCO_DE_QUEDA` e `SUPRIMIDA` com os rótulos em uso.

| Atributo | Tipo de Dado | Restrições e Chaves | Descrição |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PK`, `NOT NULL` | Chave interna gerada pelo banco. |
| `uuid` | `UUID` | `NOT NULL`, `UNIQUE` | Identificador gravado na auditoria do cadastro. |
| `codigo` | `VARCHAR(25)` | `NOT NULL`, `UNIQUE` | Código permanente usado no inventário, no histórico, nos filtros e na API. |
| `nome` | `VARCHAR(100)` | `NOT NULL`, índice único em `LOWER(nome)` | Rótulo exibido na interface. |
| `criado_em`, `atualizado_em` | `TIMESTAMP` | `NOT NULL` | Datas de cadastro e atualização. |

Uma condição pode estar associada a várias árvores e intervenções. Cada árvore referencia uma condição pelo código em `estado_fitossanitario`. Cada intervenção referencia uma condição anterior e uma resultante. As chaves estrangeiras do PostgreSQL preservam os códigos armazenados e impedem a remoção de condições em uso.

---

### 2.3. Domínio Botânico e Georreferenciamento

#### Entidade: `ARVORE`
Entidade central do catálogo municipal. Representa cada espécime arbóreo georreferenciado em Lagarto, sua página pública única, QR Code e estado fitossanitário atual (**RN01, RN06, RN07, RN08, RN17, RN19, RF01, RF03–RF09, RF11–RF18, RNF08, RNF18, RNF19**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_arvore` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador interno da árvore. |
| `codigo_identificador` | `CHAR` | 12 | `NOT NULL`, `UNIQUE` | Código identificador único legível gerado automaticamente pelo sistema (ex.: `LAG-000001` — RN07, RF04, RF15). |
| `id_especie` | `INT` | 32 bits | `FK (ESPECIE.id_especie)`, `NOT NULL` | Espécie botânica catalogada da árvore (RN08, RF05). |
| `id_bairro` | `INT` | 32 bits | `FK (BAIRRO.id_bairro)`, `NOT NULL` | Bairro ou povoado oficial de Lagarto onde está localizada (RN08, RF15). |
| `id_servidor_cadastro` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NOT NULL` | Técnico ou Administrador responsável pelo cadastro inicial (RF01). |
| `porte_estimado` | `ENUM` / `VARCHAR` | 20 | `NOT NULL`, `CHECK` | Classificação de porte: `'PEQUENO'`, `'MEDIO'` ou `'GRANDE'` (RN08, RF05). |
| `estado_fitossanitario` | `VARCHAR` | 25 | `NOT NULL`, `FK (CONDICAO_FITOSSANITARIA.codigo)` | Código da condição atual da árvore (RN08, RN17, RF05, RF09). |
| `endereco_referencia` | `VARCHAR` | 255 | `NOT NULL` | Logradouro, número aproximado ou ponto de referência (RN08, RF05). |
| `latitude` | `DECIMAL` *(ou `DOUBLE`)* | `(9,6)` | `NOT NULL`, `CHECK (-90 <= lat <= 90)` | Latitude geográfica no padrão WGS 84 / EPSG:4326 (RN07, RNF18). |
| `longitude` | `DECIMAL` *(ou `DOUBLE`)* | `(9,6)` | `NOT NULL`, `CHECK (-180 <= lon <= 180)` | Longitude geográfica no padrão WGS 84 / EPSG:4326 (RN07, RNF18). |
| `slug_url` | `VARCHAR` | 100 | `NOT NULL`, `UNIQUE` | Identificador amigável da URL da página pública única (RN06, RF12). |
| `qr_code_svg_url` | `VARCHAR` | 500 | `NOT NULL` | Caminho/URL do QR Code gerado em formato vetorial SVG para placas (RN19, RF11, RNF19). |
| `qr_code_png_url` | `VARCHAR` | 500 | `NOT NULL` | Caminho/URL do QR Code gerado em formato matricial PNG de alta resolução (RF11, RNF19). |
| `contador_acessos` | `BIGINT` | 64 bits | `NOT NULL`, `DEFAULT 0` | Total acumulado de visualizações na página pública única (RF03, RF13, RNF08). |
| `observacoes` | `TEXT` | — | `NULL` | Observações técnicas gerais sobre o entorno ou espécime. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora da catalogação inicial. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última atualização de dados botânicos/fitossanitários (RF08). |

> **Restrições Estruturais de `ARVORE`:**
> - **Unicidade de Coordenadas:** Restrição composta `UNIQUE (latitude, longitude)` impedindo dois espécimes nas mesmas coordenadas exatas (**RN07, RF06**).
> - **Preservação de Registro:** Proibição de `DELETE` em nível de aplicação e banco; exclusões lógicas ocorrem apenas via atualização de `estado_fitossanitario = 'SUPRIMIDA'` (**RN17, RF09**).
> - **Índices Recomendados:** Índice composto `(id_bairro, id_especie, estado_fitossanitario)` para filtragem pública (RF15) e índice espacial/composto `(latitude, longitude)` para renderização com *clustering* no mapa (RNF06).

---

#### Entidade: `FOTO_ARVORE`
Armazena as fotografias vinculadas a uma árvore catalogada, garantindo obrigatoriedade de ao menos uma foto ativa e suporte à galeria e foto principal (**RN08, RF07, RF13, RF17, RNF07, RNF10**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_foto_arvore` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da fotografia. |
| `id_arvore` | `BIGINT` | 64 bits | `FK (ARVORE.id_arvore)`, `NOT NULL` | Árvore à qual a imagem pertence. |
| `id_servidor_upload` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NOT NULL` | Técnico ou Administrador que enviou ou substituiu a imagem (RF07). |
| `url_arquivo` | `VARCHAR` | 500 | `NOT NULL` | Endereço de armazenamento da imagem já processada/comprimida em formato otimizado (WebP — RNF07). |
| `formato` | `VARCHAR` | 10 | `NOT NULL`, `DEFAULT 'webp'` | Extensão/formato do arquivo otimizado persistido (RNF07). |
| `tamanho_bytes` | `INT` | 32 bits | `NOT NULL`, `CHECK (> 0)` | Tamanho do arquivo armazenado após compressão (entrada original limitada a 5 MB — RNF07). |
| `texto_alternativo` | `VARCHAR` | 255 | `NOT NULL` | Descrição textual da imagem para acessibilidade WCAG 2.1 AA / eMAG (RNF10). |
| `principal` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT FALSE` | Define se é a foto de capa exibida no cartão do mapa interativo (RF17). Restrição de unicidade parcial: no máximo uma foto `principal = TRUE` e `ativa = TRUE` por árvore. |
| `ativa` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT TRUE` | Indica se a foto compõe a galeria atual (`FALSE` quando substituída — RF07). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora do envio. |

---

#### Entidade: `INTERVENCAO`
Registra o histórico cronológico (linha do tempo) de ações técnicas executadas em cada árvore (**RN17, RF09, RF10, RF13**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_intervencao` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da intervenção. |
| `id_arvore` | `BIGINT` | 64 bits | `FK (ARVORE.id_arvore)`, `NOT NULL` | Árvore que recebeu a ação técnica. |
| `id_servidor` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NOT NULL` | Técnico ou Administrador responsável pela execução/registro (RN09, RF10). |
| `tipo_acao` | `ENUM` / `VARCHAR` | 35 | `NOT NULL`, `CHECK` | Tipo de intervenção: `'PODA'`, `'TRATAMENTO_FITOSSANITARIO'`, `'TRANSPLANTE'` ou `'SUPRESSAO'` (RN17, RF10). |
| `data_intervencao` | `DATE` | — | `NOT NULL` | Data efetiva da realização da intervenção em campo (RF10). |
| `parecer_tecnico` | `TEXT` | — | `NOT NULL` | Justificativa e detalhamento técnico dos procedimentos realizados (RF10). |
| `estado_anterior` | `VARCHAR` | 25 | `NOT NULL`, `FK (CONDICAO_FITOSSANITARIA.codigo)` | Condição da árvore antes da intervenção. |
| `estado_resultante` | `VARCHAR` | 25 | `NOT NULL`, `FK (CONDICAO_FITOSSANITARIA.codigo)` | Condição após a intervenção. O código `SUPRIMIDA` é obrigatório quando a ação é `SUPRESSAO` (RN17). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora do registro no sistema. |

---

#### Entidade: `FOTO_INTERVENCAO`
Armazena as fotografias opcionais anexadas a uma intervenção específica na linha do tempo da árvore (**RF10, RNF07, RNF10**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_foto_intervencao` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da foto da intervenção. |
| `id_intervencao` | `BIGINT` | 64 bits | `FK (INTERVENCAO.id_intervencao)`, `NOT NULL` | Intervenção associada. |
| `url_arquivo` | `VARCHAR` | 500 | `NOT NULL` | Caminho/URL da fotografia otimizada em WebP (RNF07). |
| `tamanho_bytes` | `INT` | 32 bits | `NOT NULL`, `CHECK (> 0)` | Tamanho da imagem comprimida em bytes. |
| `texto_alternativo` | `VARCHAR` | 255 | `NOT NULL` | Texto alternativo acessível para leitores de tela (RNF10). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora do upload. |

---

### 2.4. Domínio de Participação Social e Fiscalização

#### Entidade: `COMENTARIO`
Representa os comentários públicos publicados por cidadãos autenticados nas páginas das árvores, incluindo suporte a edição, exclusão pelo autor e ocultação por moderação com preservação para auditoria (**RN02, RN10, RN15, RF26, RF27, RF28, RF29, RF30**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_comentario` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único do comentário. |
| `id_arvore` | `BIGINT` | 64 bits | `FK (ARVORE.id_arvore)`, `NOT NULL` | Árvore cuja página recebeu o comentário. |
| `id_cidadao` | `BIGINT` | 64 bits | `FK (CIDADAO.id_usuario)`, `NOT NULL` | Cidadão autenticado autor do comentário (RN15, RF26). |
| `texto` | `TEXT` | — | `NOT NULL` | Conteúdo textual do comentário (RF27). |
| `oculto` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT FALSE` | Indica se o comentário foi ocultado da área pública por moderação (RF29, RF30). |
| `pendente_moderacao` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT FALSE` | Indica que o texto aguarda aprovação e fica visível apenas ao autor e à administração. |
| `motivo_moderacao` | `VARCHAR` | 500 | `NULL` | Justificativa registrada pelo Administrador ao ocultar o comentário (obrigatório quando `oculto = TRUE` — RF29). |
| `id_administrador_moderacao` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NULL` | Administrador que executou a moderação (RN10, RF29). |
| `moderado_em` | `TIMESTAMP` | — | `NULL` | Data e hora da aprovação ou ocultação. |
| `excluido_pelo_autor` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT FALSE` | Exclusão lógica acionada pelo próprio cidadão autor (RF28), mantendo o registro em banco se necessário para rastreabilidade. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de publicação exibida publicamente (RN15, RF27). |
| `atualizado_em` | `TIMESTAMP` | — | `NULL` | Data e hora da última edição pelo autor (RF28). |

---

#### Entidade: `CONFIGURACAO_COMENTARIOS`
Política municipal única para comentários. Alterações são restritas a administradores e registradas na auditoria com os valores anteriores e novos.

| Atributo | Tipo de Dado | Restrições e Chaves | Descrição |
| :--- | :--- | :--- | :--- |
| `id` | `BIGINT` | `PK`, `CHECK (id = 1)` | Identifica a única linha da política. |
| `uuid` | `UUID` | `NOT NULL`, `UNIQUE` | Identificador usado no log de auditoria. |
| `publicacao_ativa` | `BOOLEAN` | `NOT NULL`, padrão lógico verdadeiro | Permite o envio de novos comentários. |
| `moderacao_previa` | `BOOLEAN` | `NOT NULL`, padrão lógico falso | Exige aprovação de novos comentários e de textos editados pelo autor. |
| `criado_em`, `atualizado_em` | `TIMESTAMP` | `NOT NULL` | Datas de criação e alteração da política. |

A política vale para todos os exemplares e se aplica aos novos envios e às edições. Comentários já aguardando moderação seguem pendentes até decisão da administração. Aprovações e ocultações integram o histórico de auditoria.

---

#### Entidade: `DENUNCIA`
Registra ocorrências de irregularidades ambientais enviadas por cidadãos autenticados, vinculadas a uma árvore já catalogada ou a um ponto geográfico no mapa de Lagarto (**RN03, RN12, RN13, RF31–RF37, RNF18**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_denuncia` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único interno da denúncia. |
| `protocolo` | `CHAR` | 16 | `NOT NULL`, `UNIQUE` | Número de protocolo único gerado automaticamente (ex.: `20261125-000142` — RF34). |
| `id_cidadao` | `BIGINT` | 64 bits | `FK (CIDADAO.id_usuario)`, `NOT NULL` | Cidadão denunciante (RN03, RF31, RF35). |
| `id_categoria_denuncia` | `INT` | 32 bits | `FK (CATEGORIA_DENUNCIA.id_categoria_denuncia)`, `NOT NULL` | Classificação da irregularidade (RF31, RF45). |
| `id_arvore` | `BIGINT` | 64 bits | `FK (ARVORE.id_arvore)`, `NULL` | Árvore catalogada vinculada, quando aplicável (RN12, RF31). |
| `id_bairro` | `INT` | 32 bits | `FK (BAIRRO.id_bairro)`, `NOT NULL` | Bairro de ocorrência para filtragem operacional e relatórios (RF36, RF49). |
| `latitude` | `DECIMAL` *(ou `DOUBLE`)* | `(9,6)` | `NULL` | Latitude do ponto marcado no mapa (WGS 84) quando não vinculada a árvore catalogada (RN12, RF32, RNF18). |
| `longitude` | `DECIMAL` *(ou `DOUBLE`)* | `(9,6)` | `NULL` | Longitude do ponto marcado no mapa (WGS 84) quando não vinculada a árvore catalogada (RN12, RF32, RNF18). |
| `endereco_referencia` | `VARCHAR` | 255 | `NULL` | Ponto de referência informado pelo cidadão para localizar a ocorrência. |
| `descricao` | `TEXT` | — | `NOT NULL` | Descrição detalhada da irregularidade relatada (RN12, RF33). |
| `status` | `ENUM` / `VARCHAR` | 25 | `NOT NULL`, `DEFAULT 'ABERTA'` | Situação atual no fluxo: `'ABERTA'`, `'EM_ANALISE'`, `'VISTORIA_AGENDADA'`, `'CONCLUIDA'` ou `'IMPROCEDENTE'` (RN13, RF37). |
| `parecer_final` | `TEXT` | — | `NULL` | Síntese conclusiva exibida ao cidadão ao término da tratativa (RN13, RF35). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora da abertura da denúncia. |
| `atualizado_em` | `TIMESTAMP` | — | `NOT NULL` | Data e hora da última alteração de status ou parecer. |

> **Restrição de Vínculo Geográfico de `DENUNCIA` (RN12, RF31, RF32):**
> - Deve existir uma regra `CHECK ((id_arvore IS NOT NULL) OR (latitude IS NOT NULL AND longitude IS NOT NULL))`, assegurando que toda denúncia aponte obrigatoriamente para uma árvore catalogada ou para uma coordenada marcada no mapa.

---

#### Entidade: `TRAMITACAO_DENUNCIA`
Registra o histórico de movimentações, vistorias e pareceres técnicos emitidos por Técnicos ou Administradores ao longo do ciclo de vida de uma denúncia (**RN13, RN14, RF37, RF38**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_tramitacao` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único do evento de tramitação. |
| `id_denuncia` | `BIGINT` | 64 bits | `FK (DENUNCIA.id_denuncia)`, `NOT NULL` | Denúncia movimentada. |
| `id_servidor` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NOT NULL` | Técnico ou Administrador responsável pela mudança de status ou parecer (RN14). |
| `status_anterior` | `ENUM` / `VARCHAR` | 25 | `NOT NULL` | Status em que a denúncia se encontrava antes da ação. |
| `status_novo` | `ENUM` / `VARCHAR` | 25 | `NOT NULL` | Novo status atribuído conforme o fluxo padronizado (RN13, RF37). |
| `parecer_tecnico` | `TEXT` | — | `NOT NULL` | Parecer técnico ou justificativa da mudança de etapa (RF38). |
| `observacoes_vistoria` | `TEXT` | — | `NULL` | Anotações colhidas em vistoria de campo ou descrição das providências executadas (RF38). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora da tramitação. |

---

#### Entidade: `FOTO_DENUNCIA`
Armazena tanto as fotografias enviadas pelo cidadão como evidência inicial da denúncia quanto as fotografias das providências executadas anexadas pela equipe técnica na tramitação (**RN12, RF33, RF38, RNF07, RNF10**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_foto_denuncia` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único do anexo fotográfico. |
| `id_denuncia` | `BIGINT` | 64 bits | `FK (DENUNCIA.id_denuncia)`, `NOT NULL` | Denúncia à qual a imagem pertence. |
| `id_tramitacao` | `BIGINT` | 64 bits | `FK (TRAMITACAO_DENUNCIA.id_tramitacao)`, `NULL` | Tramitação associada quando a foto comprova providências técnicas (`NULL` para evidências enviadas na abertura pelo cidadão). |
| `origem` | `ENUM` / `VARCHAR` | 25 | `NOT NULL`, `CHECK` | Origem do anexo: `'EVIDENCIA_CIDADAO'` (RF33) ou `'PROVIDENCIA_TECNICA'` (RF38). |
| `url_arquivo` | `VARCHAR` | 500 | `NOT NULL` | Caminho/URL da imagem comprimida em WebP (RNF07). |
| `tamanho_bytes` | `INT` | 32 bits | `NOT NULL`, `CHECK (> 0)` | Tamanho em bytes após compressão (limite de entrada original de 5 MB — RNF07). |
| `texto_alternativo` | `VARCHAR` | 255 | `NOT NULL` | Descrição acessível da fotografia (RNF10). |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora do envio. |

> **Restrição de Consistência:** `CHECK ((origem = 'EVIDENCIA_CIDADAO' AND id_tramitacao IS NULL) OR (origem = 'PROVIDENCIA_TECNICA' AND id_tramitacao IS NOT NULL))`.

---

#### Entidade: `NOTIFICACAO`
Registra e controla o envio de notificações ao cidadão denunciante (no painel do usuário e via e-mail) a cada atualização de status ou emissão de parecer (**RF39**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_notificacao` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador único da notificação. |
| `id_cidadao` | `BIGINT` | 64 bits | `FK (CIDADAO.id_usuario)`, `NOT NULL` | Cidadão destinatário da notificação. |
| `id_denuncia` | `BIGINT` | 64 bits | `FK (DENUNCIA.id_denuncia)`, `NOT NULL` | Denúncia relacionada ao evento. |
| `id_tramitacao` | `BIGINT` | 64 bits | `FK (TRAMITACAO_DENUNCIA.id_tramitacao)`, `NOT NULL` | Tramitação que originou o aviso (RF39). |
| `titulo` | `VARCHAR` | 150 | `NOT NULL` | Título resumido exibido no painel e assunto do e-mail. |
| `mensagem` | `TEXT` | — | `NOT NULL` | Conteúdo informativo contendo protocolo, novo status e resumo do parecer. |
| `status_envio_email` | `ENUM` / `VARCHAR` | 20 | `NOT NULL`, `DEFAULT 'PENDENTE'` | Controle de entrega assíncrona por e-mail: `'PENDENTE'`, `'ENVIADO'` ou `'FALHA'`. |
| `enviada_email_em` | `TIMESTAMP` | — | `NULL` | Data e hora da confirmação de disparo do e-mail. |
| `lida` | `BOOLEAN` | 1 bit | `NOT NULL`, `DEFAULT FALSE` | Indica se o cidadão já visualizou a notificação no painel. |
| `lida_em` | `TIMESTAMP` | — | `NULL` | Data e hora da leitura no painel do usuário. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora de geração da notificação. |

---

### 2.5. Domínio de Auditoria e Rastreabilidade

#### Entidade: `LOG_AUDITORIA`
Trilha de auditoria imutável (*append-only*) para todas as operações críticas executadas por Técnicos e Administradores, com retenção mínima exigida de 5 anos (**RN20, RF46, RF47, RNF16**).

| Atributo | Tipo de Dado | Tamanho / Precisão | Restrições e Chaves | Descrição e Regras Aplicadas |
| :--- | :--- | :--- | :--- | :--- |
| `id_log` | `BIGINT` | 64 bits | `PK`, `NOT NULL`, `AUTO_INCREMENT` | Identificador sequencial único do evento de auditoria. |
| `id_servidor` | `BIGINT` | 64 bits | `FK (SERVIDOR.id_usuario)`, `NOT NULL` | Técnico ou Administrador que executou a operação (RN20, RF46). |
| `tipo_acao` | `ENUM` / `VARCHAR` | 35 | `NOT NULL`, `CHECK` | Ação executada: `'CADASTRO_ARVORE'`, `'EDICAO_ARVORE'`, `'REGISTRO_INTERVENCAO'`, `'TRAMITACAO_DENUNCIA'`, `'MODERACAO_COMENTARIO'`, `'GESTAO_USUARIO'`, `'GESTAO_PARAMETRO'` (RF46, RF47). |
| `entidade_afetada` | `VARCHAR` | 60 | `NOT NULL` | Nome da tabela/entidade alvo da operação (ex.: `'ARVORE'`, `'DENUNCIA'`). |
| `id_registro_afetado` | `VARCHAR` | 64 | `NOT NULL` | Identificador do registro modificado na entidade alvo. |
| `dados_anteriores` | `JSONB` *(ou `TEXT`)* | — | `NULL` | Estado do registro imediatamente antes da alteração (mascarando credenciais). |
| `dados_novos` | `JSONB` *(ou `TEXT`)* | — | `NULL` | Estado ou resumo da alteração efetuada (RN20, RF46). |
| `ip_origem` | `VARCHAR` | 45 | `NULL` | Endereço IPv4 ou IPv6 da requisição administrativa/técnica. |
| `criado_em` | `TIMESTAMP` | — | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Data e hora exatas da operação (RN20, RF46, RNF16). |

> **Restrições Estruturais de `LOG_AUDITORIA`:**
> - **Imutabilidade:** Permissões no banco de dados restringem a aplicação a `INSERT` e `SELECT` (proibição absoluta de `UPDATE` e `DELETE` — RNF16).
> - **Índices Recomendados:** Índice composto `(id_servidor, tipo_acao, criado_em)` para suportar os filtros do painel do Administrador (RF47).

---

## 3. Relacionamentos entre Entidades

A seguir estão descritos textualmente todos os relacionamentos estruturais, suas cardinalidades (notação mínima e máxima), participação e regras de integridade referencial.

### 3.1. Relacionamentos de Identidade e Acesso

1. **`USUARIO` — [Especializa-se em] — `CIDADAO`**
   - **Cardinalidade:** `1:0..1` — Um `USUARIO` (com `perfil = 'PUBLICO'`) corresponde a exatamente um registro de `CIDADAO` `(0,1)`; todo `CIDADAO` pertence obrigatoriamente a um único `USUARIO` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` / `ON UPDATE CASCADE`.

2. **`USUARIO` — [Especializa-se em] — `SERVIDOR`**
   - **Cardinalidade:** `1:0..1` — Um `USUARIO` (com `perfil IN ('TECNICO', 'ADMINISTRADOR')`) corresponde a exatamente um registro de `SERVIDOR` `(0,1)`; todo `SERVIDOR` pertence obrigatoriamente a um único `USUARIO` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` / `ON UPDATE CASCADE`.
   - **Disjunção:** Um mesmo `id_usuario` não pode existir simultaneamente em `CIDADAO` e `SERVIDOR`.

3. **`SERVIDOR` — [Cria / Gerencia] — `SERVIDOR` (Autorrelacionamento)**
   - **Cardinalidade:** `1:N` — Um `SERVIDOR` (com `perfil = 'ADMINISTRADOR'`) pode criar zero ou muitos outros registros de `SERVIDOR` `(0,N)`; cada `SERVIDOR` é criado por zero ou um Administrador `(0,1)` (sendo `NULL` apenas para a conta administrativa inicial).
   - **Integridade Referencial:** `ON DELETE RESTRICT` (RF42, RF43, RF44).

4. **`USUARIO` — [Solicita] — `TOKEN_RECUPERACAO_SENHA`**
   - **Cardinalidade:** `1:N` — Um `USUARIO` (Público, Técnico ou Administrador) pode solicitar zero ou vários tokens de recuperação de senha ao longo do tempo `(0,N)`; cada `TOKEN_RECUPERACAO_SENHA` pertence a exatamente um `USUARIO` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE CASCADE` (RF02, RF23).

### 3.2. Relacionamentos do Catálogo Botânico

5. **`ESPECIE` — [Classifica] — `ARVORE`**
   - **Cardinalidade:** `1:N` — Uma `ESPECIE` pode classificar zero ou muitas instâncias de `ARVORE` `(0,N)`; toda `ARVORE` pertence obrigatoriamente a uma única `ESPECIE` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` (impede excluir espécie com árvores catalogadas — RN08, RF45).

6. **`BAIRRO` — [Localiza] — `ARVORE`**
   - **Cardinalidade:** `1:N` — Um `BAIRRO` contém zero ou muitas instâncias de `ARVORE` `(0,N)`; toda `ARVORE` está situada obrigatoriamente em um único `BAIRRO` de referência `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` (RN08, RF15, RF45).

7. **`SERVIDOR` — [Cadastra] — `ARVORE`**
   - **Cardinalidade:** `1:N` — Um `SERVIDOR` (Técnico ou Administrador) pode cadastrar zero ou muitas instâncias de `ARVORE` `(0,N)`; cada `ARVORE` é cadastrada inicialmente por exatamente um `SERVIDOR` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` (preserva o histórico mesmo que o servidor seja desativado — RF01).

8. **`ARVORE` — [Possui] — `FOTO_ARVORE`**
   - **Cardinalidade:** `1:N` — Uma `ARVORE` possui obrigatoriamente uma ou muitas fotografias `(1,N)` (regra de negócio RN08/RF07 exige ao menos uma foto ativa no cadastro); cada `FOTO_ARVORE` pertence a exatamente uma `ARVORE` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT` (árvores não são apagadas fisicamente — RF09).

9. **`SERVIDOR` — [Envia] — `FOTO_ARVORE`**
   - **Cardinalidade:** `1:N` — Um `SERVIDOR` pode enviar zero ou muitas fotografias de árvores `(0,N)`; cada `FOTO_ARVORE` é enviada por exatamente um `SERVIDOR` `(1,1)`.
   - **Integridade Referencial:** `ON DELETE RESTRICT`.

10. **`ARVORE` — [Recebe] — `INTERVENCAO`**
    - **Cardinalidade:** `1:N` — Uma `ARVORE` pode possuir zero ou muitas intervenções em sua linha do tempo `(0,N)`; cada `INTERVENCAO` refere-se obrigatoriamente a uma única `ARVORE` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN17, RF10).

11. **`SERVIDOR` — [Executa / Registra] — `INTERVENCAO`**
    - **Cardinalidade:** `1:N` — Um `SERVIDOR` (Técnico ou Administrador) pode registrar zero ou muitas intervenções `(0,N)`; cada `INTERVENCAO` é registrada por exatamente um `SERVIDOR` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN09, RF10).

12. **`INTERVENCAO` — [Anexa] — `FOTO_INTERVENCAO`**
    - **Cardinalidade:** `1:N` — Uma `INTERVENCAO` pode conter zero ou muitas fotografias opcionais `(0,N)`; cada `FOTO_INTERVENCAO` pertence a exatamente uma `INTERVENCAO` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (preservação da linha do tempo histórica — RF10).

### 3.3. Relacionamentos de Comentários e Moderação

13. **`ARVORE` — [Recebe] — `COMENTARIO`**
    - **Cardinalidade:** `1:N` — Uma `ARVORE` pode receber zero ou muitos comentários em sua página pública `(0,N)`; cada `COMENTARIO` é vinculado a exatamente uma `ARVORE` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN02, RF26).

14. **`CIDADAO` — [Publica] — `COMENTARIO`**
    - **Cardinalidade:** `1:N` — Um `CIDADAO` autenticado pode publicar zero ou muitos comentários `(0,N)`; cada `COMENTARIO` tem exatamente um `CIDADAO` como autor `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN15, RF26, RF28).

15. **`SERVIDOR` — [Modera] — `COMENTARIO`**
    - **Cardinalidade:** `1:N` — Um `SERVIDOR` (restrito ao perfil `'ADMINISTRADOR'` via validação de negócio/RBAC) pode moderar/ocultar zero ou muitos comentários `(0,N)`; cada `COMENTARIO` pode ser moderado por zero ou um Administrador `(0,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN10, RF29, RF30).

### 3.4. Relacionamentos de Denúncias, Tramitação e Notificações

16. **`CIDADAO` — [Registra] — `DENUNCIA`**
    - **Cardinalidade:** `1:N` — Um `CIDADAO` autenticado pode registrar zero ou muitas denúncias `(0,N)`; cada `DENUNCIA` pertence obrigatoriamente a um único `CIDADAO` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN03, RF31, RF35).

17. **`CATEGORIA_DENUNCIA` — [Categoriza] — `DENUNCIA`**
    - **Cardinalidade:** `1:N` — Uma `CATEGORIA_DENUNCIA` classifica zero ou muitas denúncias `(0,N)`; cada `DENUNCIA` possui obrigatoriamente uma `CATEGORIA_DENUNCIA` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RF31, RF45).

18. **`BAIRRO` — [Delimita] — `DENUNCIA`**
    - **Cardinalidade:** `1:N` — Um `BAIRRO` agrupa zero ou muitas denúncias `(0,N)`; cada `DENUNCIA` está associada a um `BAIRRO` `(1,1)` para filtros e estatísticas.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RF36).

19. **`ARVORE` — [É objeto de] — `DENUNCIA`**
    - **Cardinalidade:** `1:N` (Opcional no lado da denúncia) — Uma `ARVORE` catalogada pode ser alvo de zero ou muitas denúncias `(0,N)`; cada `DENUNCIA` pode referenciar zero ou uma `ARVORE` `(0,1)` (sendo obrigatória a marcação de coordenadas `latitude`/`longitude` quando `id_arvore` for `NULL`).
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN12, RF31, RF32).

20. **`DENUNCIA` — [Possui histórico de] — `TRAMITACAO_DENUNCIA`**
    - **Cardinalidade:** `1:N` — Uma `DENUNCIA` pode possuir zero ou muitas tramitações ao longo do seu ciclo de vida `(0,N)`; cada `TRAMITACAO_DENUNCIA` pertence obrigatoriamente a uma única `DENUNCIA` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN13, RF37, RF38).

21. **`SERVIDOR` — [Tramita / Emite parecer] — `TRAMITACAO_DENUNCIA`**
    - **Cardinalidade:** `1:N` — Um `SERVIDOR` (Técnico ou Administrador) pode realizar zero ou muitas tramitações `(0,N)`; cada `TRAMITACAO_DENUNCIA` é registrada por exatamente um `SERVIDOR` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN14, RF37, RF38).

22. **`DENUNCIA` — [Anexa] — `FOTO_DENUNCIA`**
    - **Cardinalidade:** `1:N` — Uma `DENUNCIA` pode receber zero ou muitas fotografias (evidências do cidadão e/ou providências técnicas) `(0,N)`; cada `FOTO_DENUNCIA` pertence a exatamente uma `DENUNCIA` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RN12, RF33, RF38).

23. **`TRAMITACAO_DENUNCIA` — [Comprova com] — `FOTO_DENUNCIA`**
    - **Cardinalidade:** `1:N` (Opcional no lado da foto) — Uma `TRAMITACAO_DENUNCIA` pode anexar zero ou muitas fotografias de providências executadas `(0,N)`; uma `FOTO_DENUNCIA` vincula-se a zero ou uma `TRAMITACAO_DENUNCIA` `(0,1)` (`NULL` quando for evidência enviada pelo cidadão na abertura).
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RF38).

24. **`CIDADAO` — [Recebe] — `NOTIFICACAO`**
    - **Cardinalidade:** `1:N` — Um `CIDADAO` recebe zero ou muitas notificações `(0,N)`; cada `NOTIFICACAO` destina-se a exatamente um `CIDADAO` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE CASCADE` (ou `RESTRICT` mantendo histórico — RF39).

25. **`DENUNCIA` — [Origina] — `NOTIFICACAO`**
    - **Cardinalidade:** `1:N` — Uma `DENUNCIA` gera zero ou muitas notificações `(0,N)`; cada `NOTIFICACAO` refere-se a exatamente uma `DENUNCIA` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RF39).

26. **`TRAMITACAO_DENUNCIA` — [Dispara] — `NOTIFICACAO`**
    - **Cardinalidade:** `1:1` (ou `1:N`) — Cada `TRAMITACAO_DENUNCIA` dispara uma `NOTIFICACAO` correspondente ao cidadão denunciante `(0,N)`; cada `NOTIFICACAO` é originada por exatamente uma `TRAMITACAO_DENUNCIA` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (RF39).

### 3.5. Relacionamentos de Auditoria

27. **`SERVIDOR` — [Gera] — `LOG_AUDITORIA`**
    - **Cardinalidade:** `1:N` — Um `SERVIDOR` (Técnico ou Administrador) gera zero ou muitos registros em `LOG_AUDITORIA` `(0,N)`; todo registro de `LOG_AUDITORIA` é atribuído obrigatoriamente a exatamente um `SERVIDOR` `(1,1)`.
    - **Integridade Referencial:** `ON DELETE RESTRICT` (garantia de retenção mínima de 5 anos e imutabilidade — RN20, RF46, RNF16).

---

## 4. Notas de Implementação Sênior sobre Rastreabilidade de Requisitos

- **Contagem Assíncrona de Acessos (RF03, RNF08):** O atributo `ARVORE.contador_acessos` (`BIGINT`) consolida o total persistido no banco de dados. Para não degradar o SLA de carregamento (< 2s em 4G — RNF05) e evitar duplicidade por recarregamentos sucessivos, recomenda-se que a aplicação realize deduplicação por sessão/IP em camada de cache em memória (ex.: Redis com TTL configurável) e sincronize os incrementos em lote de forma assíncrona no campo `contador_acessos`.
- **Unicidade em Contas Desativadas (RN11, RF21, RF43):** O uso de índices únicos parciais (`WHERE ativo = TRUE`) sobre `USUARIO.email_hash` e `CIDADAO.cpf_hash` atende literalmente à regra *"permitindo apenas um cadastro ativo por CPF e por e-mail"*, possibilitando reativação ou novo cadastro caso uma conta anterior tenha sido formalmente desativada.
- **Exportação GeoJSON e Relatórios (RF49, RNF18, RNF19):** A modelagem normalizada de `ARVORE` com `latitude`/`longitude` em `DECIMAL(9,6)` (WGS 84), associada a `ESPECIE` e `BAIRRO`, permite serialização direta para *FeatureCollection* GeoJSON e exportação tabular em CSV (UTF-8) e PDF sem necessidade de junções complexas ou conversões de projeção.
