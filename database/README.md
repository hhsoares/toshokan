# Banco de dados do Toshokan

O Toshokan cobre o contexto **Cadastro de catálogo** do segmento Mídia, Conteúdo e Streaming. O MongoDB guarda contas, solicitações e revisões de livros. O modelo documental permite registrar campos editoriais opcionais e armazenar a capa personalizada no mesmo documento da revisão. Os PDFs são lidos do sistema de arquivos.

## Modelo documental

```mermaid
flowchart LR
    R["user_requests"] -->|aprovação cria a conta| U["users"]
    P["Arquivo PDF"] -->|nome gera o identificador| M["catalog_metadata"]
    U -.->|e-mail registrado em updated_by| M
```

Cada conta e cada solicitação têm `_id` do tipo `ObjectId`. Na aprovação, o sistema cria uma conta e remove a solicitação correspondente. Cada PDF pode ter uma revisão em `catalog_metadata`. O `_id` desse documento corresponde aos primeiros 24 caracteres hexadecimais do SHA-256 do nome do arquivo. Renomear o PDF altera o identificador usado pelo catálogo. A relação entre o nome do PDF e a revisão é resolvida pelo back-end. `updated_by` guarda o e-mail do editor no momento da alteração.

| Coleção | Campos | Regra |
| --- | --- | --- |
| `users` | `_id`, `first_name`, `last_name`, `email`, `password`, `is_librarian` | E-mail único na coleção. `is_librarian` é booleano. Nomes e senha podem ser nulos em contas OAuth. |
| `users` | `suspended`, `suspension_until`, `status` | Opcionais. Suspensão é booleana, com prazo ISO 8601 em texto ou nulo. `status` pode estar presente em contas criadas por aprovação. |
| `user_requests` | `_id`, `first_name`, `last_name`, `email`, `password`, `is_librarian`, `status` | Nomes, e-mail e senha são textos não vazios. E-mail único na coleção, papel de leitor e estado `pending`. O back-end verifica e-mails nas duas coleções ao cadastrar. |
| `catalog_metadata` | `_id`, `title`, `updated_at`, `updated_by` | Campos obrigatórios. Título e e-mail do editor em texto. `updated_at` é data BSON em UTC. |
| `catalog_metadata` | `author`, `isbn`, `publisher`, `published`, `language`, `subjects`, `description`, `source_path` | Textos opcionais. `source_path` identifica o registro consultado no Open Library. |
| `catalog_metadata` | `has_saved_cover`, `cover_data` | Opcionais. Flag booleana e imagem JPEG armazenada como binário BSON. |

| Índice | Consulta atendida |
| --- | --- |
| `users.email` único | Login, autorização do administrador e verificação de duplicatas. |
| `user_requests.email` único | Verificação de solicitações duplicadas. |
| `user_requests.status` | Listagem de pedidos pendentes. |
| `_id` padrão nas três coleções | Busca de contas e pedidos por identificador e carga das revisões dos PDFs ativos. |

O diretório do acervo define os títulos disponíveis. O painel conta um livro como revisado quando sua revisão salva tem `updated_at`. A avaliação de completude usa título, autor e descrição após combinar os dados do PDF com a revisão salva.

## Preparar e testar a base

Use o Python e o `.env` indicados no [README principal](../README.md). Use uma credencial do Atlas com acesso ao banco `toshokan_demo` e permissão para criar suas coleções e índices. Os comandos selecionam `toshokan_demo` e usam a conexão configurada no `.env`.

```sh
python -m database.demo setup
python -m database.demo queries
python -m database.demo check
python -m database.demo serve
```

O `setup` pede uma senha fictícia e cria duas contas e um pedido pendente. A mesma senha inicial vale para `admin@toshokan.example`, `leitor@toshokan.example` e a conta `pendente@toshokan.example` quando aprovada. O fluxo de login atual armazena essas senhas em texto puro, por isso use uma senha criada exclusivamente para a demonstração. Para execução não interativa, a variável `TOSHOKAN_DEMO_PASSWORD` pode fornecer a senha fictícia.

Os PDFs e as revisões foram preparados para mostrar três estados. **Arte em papel** tem revisão completa. **Céu de inverno** tem revisão salva com descrição vazia. **Mapas de bairro** entra no catálogo a partir do PDF. A carga inicial produz **3 disponíveis, 2 revisados, 1 aguardando revisão e 33,3% completos**. Executar `setup` novamente preserva as contas e as revisões já criadas.

O servidor de demonstração atende em [127.0.0.1:5001](http://127.0.0.1:5001). Para conferir o painel, entre como administrador. Para testar o catálogo e abrir um PDF, entre como leitor.

O acervo ativo fica em `database/demo_books/`. Os arquivos de exemplo em `database/sample_books/` são copiados quando faltam tanto no acervo quanto na pasta `.removed/`. Os PDFs enviados na demonstração entram no catálogo e na exportação. Quando o bibliotecário remove uma obra, o PDF é movido para `.removed/` e os indicadores passam a considerar apenas os livros ativos.

## Cinco consultas principais

| Pergunta | Operação |
| --- | --- |
| Qual é a conta associada ao e-mail do administrador? | `find_one` por e-mail em `users`, com projeção dos campos exibidos. |
| Quantas contas existem por perfil? | `aggregate` com `$group` por `is_librarian` em `users`. |
| Quais cadastros esperam aprovação? | `find` por `status: "pending"` em `user_requests`. |
| Quais PDFs disponíveis têm revisão registrada? | `find` com `_id: { $in: [...] }` em `catalog_metadata`, usando os IDs dos PDFs do acervo. |
| Quantos livros foram revisados e quais campos editoriais faltam? | Consolidação das revisões retornadas pelo banco com os metadados dos PDFs, seguindo o critério do painel. |

`queries` gera JSON para inspeção. `check` verifica se o MongoDB rejeita um e-mail duplicado e uma solicitação com estado inválido. Veja os [resultados observados](evidencias.md).

## Exportação e recuperação

Exporte a base de demonstração com os PDFs e os nomes usados para associá-los às revisões. Faça a exportação com a demonstração em repouso, para evitar gravações durante a leitura das coleções.

```sh
python -m database.demo export ~/toshokan-demo.zip
```

O ZIP contém três matrizes em Extended JSON em `collections/`, os PDFs ativos em `books/` e os removidos em `books/.removed/`. O arquivo inclui as contas fictícias do ambiente, então mantenha-o fora do Git. Para recuperar em outra instância, configure o `.env` para a conexão de destino e execute `python -m database.demo setup --schema-only` em uma base de demonstração vazia. Importe cada matriz com `mongoimport --jsonArray` na coleção com o mesmo nome. Substitua o acervo demonstrativo inicial pelo conteúdo de `books/` extraído do ZIP, preservando os nomes dos arquivos e a subpasta `.removed/`, e rode `queries` para conferir a carga.
