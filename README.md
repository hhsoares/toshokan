# toshokan 図書館 #

Biblioteca virtual desenvolvida como projeto acadêmico. O Toshokan oferece um catálogo de livros em PDF para leitura no navegador.

Projeto final de Tratamento e Armazenamento de Informações (TAI) da FACAMP, no segmento 16 – Mídia, Conteúdo e Streaming, com foco em cadastro de catálogo.

## Stack:

- HTML
- CSS
- Vue.js
- Flask
- MongoDB

## Objetivo: Construir uma biblioteca digital com:

- Design projetado com o Figma, respeitando padrões utilizados na indústria
- Interface interativa e responsiva com Vue.js
- Backend estruturado com Flask
- Banco de dados NoSQL com MongoDB
- Controle de acesso para bibliotecários e usuários
- Catálogo gerado a partir dos arquivos PDF do acervo

## Funcionalidades:

- Autenticação com login e register
- Diferenciação entre usuários comuns e bibliotecários
- Catálogo com capas, título e autor, além do ISBN quando cadastrado
- Leitor de PDF com navegação por páginas, ajuste à tela e zoom
- Administração de usuários e aprovação de cadastros
- Pesquisa e filtro de livros por nome, autor ou ISBN
- Modais com blur de fundo para interações

## Adicionar ebooks

Entre como bibliotecário, abra **library** ou **book metadata** e clique em **Add book**. Escolha um PDF de até 100 MB e clique em **Add to library**. O livro aparece no catálogo após o envio e a página abre o editor de metadados. Renomeie o PDF antes de enviar se já houver um livro com o mesmo nome de arquivo.

Na execução padrão, o acervo fica na pasta `books/`, ao lado de `run.py`. Também é possível copiar PDFs diretamente para essa pasta. O aplicativo usa os metadados disponíveis e recorre ao nome do arquivo quando falta o título. A capa do PDF é gerada a partir da primeira página.

Entre no Toshokan, clique na capa de um livro e selecione **read**. O MongoDB continua armazenando as contas. Os arquivos do acervo ficam no sistema de arquivos e são ignorados pelo Git.

## Editar capas e metadados

Entre como administrador e abra **book metadata**. Selecione um livro e busque no Open Library por ISBN ou por título e autor. Em **Review match**, confira a edição, ajuste os campos e escolha se deseja usar a capa encontrada. Para livros ausentes no Open Library, é possível editar os campos e enviar uma imagem de capa.

As alterações ficam na coleção `catalog_metadata` do MongoDB. O PDF original permanece na pasta do acervo. Use `OPEN_LIBRARY_CONTACT` no `.env` para identificar o projeto para o serviço em instalações que fazem consultas frequentes.

## Remover ebooks

Abra o livro em **Book metadata** e confirme em **Remove book**. Ele sai do catálogo e deixa de abrir no leitor. O PDF fica na subpasta oculta `.removed/` do acervo e os metadados ficam no MongoDB. Para recuperar a obra, mova o PDF arquivado de volta ao acervo com seu nome original.

## Instalação

### Clonar o repositório

```sh
git clone https://github.com/hhsoares/toshokan.git
cd toshokan
```

### Criar o ambiente virtual

Use Python 3.12 com OpenSSL. No macOS, use o Python do Homebrew ou do python.org. O Python do Xcode pode usar LibreSSL, que falha em conexões TLS com o MongoDB Atlas neste projeto.

**Linux e macOS**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```
**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Instalar as dependências

```sh
python -m pip install -r requirements.txt
```

### Configurar o MongoDB Atlas

1. Crie ou selecione um cluster no Atlas.
2. Em **Network Access**, autorize o IP da máquina que executará a aplicação.
3. Crie um usuário do banco com leitura e escrita em `toshokan_demo` e permissão para criar coleções e índices nessa base.
4. Em **Connect → Drivers**, selecione Python e copie a URI para um arquivo `.env` na raiz do projeto.

```dotenv
MONGO_URI="mongodb+srv://<seu_username>:<sua_senha>@<seu_cluster>/libraryDb?retryWrites=true&w=majority"
FLASK_SECRET_KEY=<chave_aleatoria_com_pelo_menos_32_caracteres>
```

Substitua os valores de exemplo pelos dados de conexão. Para gerar a chave de sessão, execute `python -c "import secrets; print(secrets.token_hex(32))"`. Consulte as [instruções de conexão do Atlas](https://www.mongodb.com/docs/atlas/connect-to-database-deployment/).

## Demonstração com dados fictícios

Use este fluxo para a entrega da FACAMP. Na raiz do projeto, com o ambiente virtual ativo e o `.env` configurado, prepare a carga e inicie o servidor.

```sh
python -m database.demo setup
python -m database.demo serve
```

O `setup` pede uma senha fictícia para as contas de exemplo. Em [127.0.0.1:5001](http://127.0.0.1:5001), use `admin@toshokan.example` como administrador ou `leitor@toshokan.example` como leitor, com a senha escolhida na primeira configuração. Para iniciar novamente, execute apenas `python -m database.demo serve`.

A demonstração usa a base `toshokan_demo`. Os três PDFs de exemplo são copiados de `database/sample_books/` para o acervo local em `database/demo_books/`. Os PDFs enviados pelo site da demonstração também ficam nesse acervo.

Para conferir as consultas e as regras de integridade do banco, execute estes comandos com o ambiente virtual ativo.

```sh
python -m database.demo queries
python -m database.demo check
```

Veja o [modelo, as consultas e o procedimento de exportação](database/README.md) e os [resultados da validação](database/evidencias.md).

## Executar com acervo próprio

Prepare uma base com uma conta de bibliotecário. O comando abaixo usa a base indicada na URI do `.env` (`libraryDb` no exemplo). A conta do Atlas precisa de acesso a essa base.

```sh
python run.py
```

Abra [127.0.0.1:5000](http://127.0.0.1:5000). Adicione os PDFs à pasta `books/` ou entre como bibliotecário e use **Add book**.

## Equipe da entrega FACAMP

- Guilherme Henrique Alves Pereira | RA: 202112033
- Hugo Soares Guimarães | RA: 201910099
- João Pedro de Paula Silva | RA: 202212014
- Lucas Gonçalves Monteferrante | RA: 201912020
- Pedro Pellegrina Alba | RA: 202110411

O projeto original é de Guilherme Henrique Alves Pereira e Hugo Soares Guimarães.
