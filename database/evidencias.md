# Validação do banco de dados

Execução de 1 de dezembro de 2026 no MongoDB Atlas, usando a base `toshokan_demo` e os PDFs da pasta `sample_books/`.

## Consultas executadas

Resultados resumidos de `python -m database.demo queries` após a carga inicial.

| Consulta | Resultado observado |
| --- | --- |
| Conta por e-mail | `admin@toshokan.example` encontrada com `is_librarian: true`. |
| Contas por perfil | 1 administrador e 1 leitor. |
| Pedidos pendentes | 1 pedido em `pending` para `pendente@toshokan.example`. |
| Revisões por ID do PDF | Arte em papel (`3d3045a193189298afa91f76`) e Céu de inverno (`6f13a254b53bdd4146e626a9`). |
| Indicadores editoriais | 3 PDFs, 2 revisados, 1 aguardando revisão e 1 com metadados completos. Faltava a descrição em Céu de inverno e em Mapas de bairro. |

## Integridade e integração

| Verificação | Resultado observado |
| --- | --- |
| Estrutura criada por `setup` | 3 coleções com validação. Índice `unique_email` em `users` e `user_requests`. Índice `request_status` em `user_requests`. |
| Segunda execução de `setup` | As contagens e as credenciais da carga inicial foram preservadas. |
| E-mail duplicado em `users` | MongoDB rejeitou a inserção com o código `11000`. |
| Solicitação com estado inválido | MongoDB rejeitou a inserção com o código `121`. |
| Login e autorização | Login dos dois perfis retornou HTTP 200. O painel abriu para o administrador e retornou HTTP 403 para o leitor. |
| Cadastro e aprovação | A solicitação de teste retornou HTTP 201. A aprovação retornou HTTP 200 e permitiu o login da nova conta. |
| Catálogo e leitura | A aplicação retornou 3 livros. O leitor, o PDF e a capa gerada responderam com sucesso. |
| Revisão editorial | A alteração de teste em Mapas de bairro foi salva. A contagem de metadados completos subiu de 1 para 2. |
| Exportação | O ZIP continha três matrizes Extended JSON iguais aos documentos consultados e os três PDFs com conteúdo idêntico aos originais. |

Os dados temporários dos testes de aprovação e revisão foram removidos ao final. As consultas voltaram aos resultados da carga inicial. Os testes de rotas usaram o cliente de testes do Flask com a conexão ao Atlas, e o servidor de demonstração foi verificado separadamente por HTTP.
