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
