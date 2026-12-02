# toshokan 図書館 #

Biblioteca virtual desenvolvida como projeto acadêmico. O Toshokan oferece um catálogo de livros em PDF para leitura no navegador.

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

## Instalação e execução:

### Acessar a pasta do projeto
```sh
cd toshokan
```

### Criar o ambiente virtual:

Use Python 3.12 com OpenSSL. No macOS, use o Python do Homebrew ou do python.org. O Python do Xcode pode usar LibreSSL, que falha em conexões TLS com o MongoDB Atlas neste projeto.

Linux/macOS
```sh
python3.12 -m venv .venv
source .venv/bin/activate
```
Windows
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```
### Instalar as dependências:
```sh
python -m pip install -r requirements.txt
```

### Configurar o MongoDB:

#### No Atlas:

- Criar uma nova organização (tanto faz o nome)
- Criar um novo projeto (tanto faz o nome)
- Criar um novo cluster (tanto faz o nome)
- Pegar o endereço da URI par inserir no Compass

### Criar um arquivo .env com suas configurações:
```
MONGO_URI="mongodb+srv://<seu_username>:<sua_senha>@<seu_cluster>/libraryDb?retryWrites=true&w=majority"
FLASK_SECRET_KEY=<chave_aleatoria_com_pelo_menos_32_caracteres>
```
Para gerar a chave de sessão, execute `python -c "import secrets; print(secrets.token_hex(32))"`.
No Atlas, copie a URI de conexão para Python e substitua os valores de exemplo. O caminho `/libraryDb` seleciona a base usada por `python run.py`.

### Iniciar o servidor:
```sh
python run.py
```
### Acessar o sistema:

Em um navegador de internet, acessar o endereço http://127.0.0.1:5000

## Demonstração com dados fictícios

Com o ambiente virtual ativo e o `.env` configurado, execute os comandos a seguir na raiz do projeto.

```sh
python -m database.demo setup
python -m database.demo queries
python -m database.demo check
python -m database.demo serve
```

O `setup` pede uma senha fictícia para as contas de exemplo. Use `admin@toshokan.example` como administrador ou `leitor@toshokan.example` como leitor em [127.0.0.1:5001](http://127.0.0.1:5001). Essa execução usa a base `toshokan_demo`. Os comandos copiam os três PDFs iniciais de `database/sample_books/` para o acervo local em `database/demo_books/`. PDFs enviados pelo site da demonstração ficam nesse acervo local.

Veja o [modelo, as consultas e o procedimento de exportação](database/README.md) e os [resultados da validação](database/evidencias.md).

## Dupla:

- Guilherme Henrique Alves Pereira | RA: 202112033
- Hugo Soares Guimarães | RA: 201910099
