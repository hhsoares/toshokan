# toshokan 図書館 #

Biblioteca virtual desenvolvida como projeto acadêmico. O Toshokan oferece um catálogo de ebooks e leitura de EPUBs e PDFs pelo navegador.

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
- Catálogo gerado a partir dos arquivos EPUB e PDF do acervo

## Funcionalidades:

- Autenticação com login e register
- Diferenciação entre usuários comuns e bibliotecários
- Catálogo com capas, título e autor, além do ISBN quando disponível no EPUB
- Leitor integrado com navegação por páginas, sumário para EPUB e zoom para PDF
- Administração de usuários e aprovação de cadastros
- Pesquisa e filtro de livros por nome, autor ou ISBN
- Modais com blur de fundo para interações

## Adicionar ebooks

Coloque os arquivos `.epub` e `.pdf` diretamente na pasta `books/`, ao lado de `run.py`. Recarregue o catálogo após adicionar ou remover um arquivo. O aplicativo usa os metadados disponíveis e recorre ao nome do arquivo quando falta o título. A capa do PDF é gerada a partir da primeira página.

Entre no Toshokan, clique na capa de um livro e selecione **read**. O MongoDB continua armazenando as contas. Os arquivos do acervo ficam no sistema de arquivos e são ignorados pelo Git.

## Editar capas e metadados

Entre como administrador e abra **book metadata**. Selecione um livro e busque no Open Library por ISBN ou por título e autor. Em **Review match**, confira a edição, ajuste os campos e escolha se deseja usar a capa encontrada. Para livros ausentes no Open Library, é possível editar os campos e enviar uma imagem de capa.

As alterações ficam na coleção `catalog_metadata` do MongoDB. O arquivo PDF ou EPUB permanece na pasta `books/` com o mesmo conteúdo. Use `OPEN_LIBRARY_CONTACT` no `.env` para identificar o projeto para o serviço em instalações que fazem consultas frequentes.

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
MONGO_URI="mongodb+srv://<seu_username>:<sua_senha>@<seu_cluster>/LibraryDb?retryWrites=true&w=majority&appName=LibraryDb"
FLASK_SECRET_KEY=<chave_aleatoria_com_pelo_menos_32_caracteres>
```
Para gerar a chave de sessão, execute `python -c "import secrets; print(secrets.token_hex(32))"`.
Para pegar a URI corretamente, no Mongo Atlas, pegue a conexão para Python (irá conter seu usuário, sua senha e o seu cluster) e altere a parte final (após o .net) para /LibraryDb?retryWrites=true&w=majority&appName=LibraryDb

### Iniciar o servidor:
```sh
python run.py
```
### Acessar o sistema:

Em um navegador de internet, acessar o endereço http://127.0.0.1:5000

O programa automaticamente criará um usuário:
- e-mail: admin@admin.com
- senha: 123

## Dupla:

- Guilherme Henrique Alves Pereira | RA: 202112033
- Hugo Soares Guimarães | RA: 201910099
