# Arquitetura

Visão técnica do Acelerador RM: peças, rotas, banco, segurança e fluxos de dados. Para o uso das
telas, veja o [Guia do analista](GUIA_DO_ANALISTA.md); para trabalhar no código, o
[Desenvolvimento](DESENVOLVIMENTO.md).

## 1. Visão geral

```
                 Navegador do analista  ──  http://127.0.0.1:8765
                              │
                 ┌────────────▼─────────────────────────────┐
                 │ Conector (python conector_rm.py, 2.x)     │  máquina do analista
                 │  - serve as páginas do site oficial       │
                 │  - /rm, /rm/lote, /rm/varios -> RM        │
                 │  - bases do RM guardadas e testadas       │
                 └───────┬───────────────────────┬──────────┘
          páginas + /api/*│                       │ REST DataServer (Basic Auth)
                         ▼                       ▼
     ┌─────────────────────────────┐   ┌──────────────────────────┐
     │ Site Next.js + API FastAPI  │   │ RM do cliente (1+ bases)  │
     │ (Vercel, 1 função Python)   │   │ rede interna / VPN /      │
     └──────────────┬──────────────┘   │ localhost                 │
                    ▼                  └──────────────────────────┘
     ┌─────────────────────────────┐
     │ Neon Postgres (ou SQLite)   │
     │ uso, XMLs contribuídos,     │
     │ parâmetros e fórmulas       │
     │ enviados, anotações do time,│
     │ configuração de clientes    │
     └─────────────────────────────┘
```

O site também funciona direto pela Vercel (sem o conector, ou com o conector por CORS + código de
pareamento), mas esse modo depende da permissão de "rede local" do navegador. Por isso o caminho
recomendado é abrir pelo conector.

- **O servidor nunca fala com o RM.** Quem fala é o conector, na máquina do analista.
- **Arquivos estáticos versionados** (não mudam sem deploy): `data/xml_base/` (biblioteca de XMLs),
  `data/regras_xml.json` (índice de regras), `data/parametros_base/` (base fixa de XML de
  parâmetros: `catalogo.json` + `arquivos/`), `public/conector/conector_rm.py`.

## 2. Backend: uma função só

A Vercel empacota `api/index.py` e tudo o que ele importa como **uma única função serverless**.
Consequências:

- **Um erro de import em qualquer módulo derruba a API inteira.** Mitigação: `scripts/smoke_test.py`
  importa a API e chama as rotas principais; roda antes de todo commit.
- **Cold start conta.** Por isso: leitura pesada é pré-calculada (índice de regras dos XMLs),
  imports pesados são tardios (`pdfplumber`, `openpyxl` dentro das funções), o log de uso roda em
  segundo plano (`BackgroundTasks`) e o índice da biblioteca é lido uma vez por processo
  (`lru_cache`).
- **Sem disco persistente.** Tudo o que precisa sobreviver vai para o banco.

### Módulos (`api/_lib/`)

| Módulo | Responsabilidade |
|---|---|
| `config.py` | Grupos de movimento (1.1 a 4.1), pastas da biblioteca |
| `xml_cleaner.py` | Higienização de XML (zera campos que amarram ao ambiente de origem) |
| `pesquisa_xml.py` | Pesquisa global por código/descrição (sem acento, com cache) |
| `parametros_gerais.py` | Lê XMLs de parâmetros gerais do RM (código, páginas, tipos e valores) e indexa a base fixa `data/parametros_base/` (`catalogo.json` + `arquivos/`, um arquivo por conteúdo) |
| `modulos.py` | Os 5 módulos do BackOffice (Compras, Estoque e Faturamento = `materiais`, um só; as chaves antigas `compras`/`estoque`/`faturamento` continuam aceitas) e as traduções: prefixo do código de parâmetro, letra de aplicação da fórmula e grupo de XML → módulo |
| `nomenclatura.py` | Nome amigável em português a partir de nome de arquivo/código técnico (siglas mantidas) |
| `anotacoes.py` | Nome, descrição, categoria e módulos cadastrados pelo analista por cima da base fixa (tabela `anotacao_biblioteca`) |
| `backoffice/documento.py` | Leitura da MIT 041 (pdfplumber): limpa cabeçalho/marcadores, acha títulos numerados (sumário + regras de numeração), junta tabelas que continuam na página seguinte |
| `backoffice/comum.py` | Peças comuns aos interpretadores: seções esperadas, pontos (erro/atenção/info com trecho e página), conferências gerais do documento e leitura da tabela de escopo |
| `backoffice/patrimonio.py`, `fiscal.py`, `financeiro.py`, `contabil.py` | Um interpretador por módulo, cada um com as suas seções, extrações e conferências (independentes entre si) |
| `formulas_totvs.py` | Lê e monta arquivos `.TotvsFormula` (gzip + `ArrayOfRMSImpExpDataItem`): separa as fórmulas sem alterar os itens (o `Crc` continua válido) |
| `download.py` | Resposta de download com nome de arquivo seguro (ASCII + UTF-8) |
| `regras_xml.py` | Lê os parâmetros do XML de tipo de movimento e gera a **regra de negócio** |
| `mit41/pre_processador.py` | Estrutura do PDF da MIT: índice, subprocessos, AS IS/TO BE/GAP |
| `mit41/parser.py` | Lê a saída do interpretador (`[INICIO_MOVIMENTO]`, `CAMPO=valor`) |
| `mit41/sinonimos.py`, `matcher.py` | Sugestão de grupo por termos com peso, plural e busca aproximada |
| `mit41/requisitos.py` | O que a MIT pede por movimento, com a frase que justifica (negação, ambiguidade) |
| `mit41/analise.py` | Cruza requisitos x regras dos XMLs: status, ficha, ajustes, pendências, fluxo |
| `cnab/` | Layouts e validadores CNAB 240/400 (genérico FEBRABAN, BB, Caixa), corretor 240 |
| `registro_online_boleto/` | Regras universais de boleto e XML de registro online da Caixa (SIGCB) |
| `dataserver/` | Gerador de DataServer: base de módulos, lote, Excel, XML, planilha-modelo |
| `seguranca.py` | Chave de API, cliente efetivo e limite por minuto (opcionais) |
| `clientes.py` | Configuração por cliente (tabela `cliente`) |
| `db.py`, `models.py` | Conexão (Neon com pool, SQLite em dev), tabelas e migração automática |
| `registro_uso.py` | Log de uso; falha no log nunca derruba a ferramenta |

## 3. Rotas da API

Todas sob `/api`. A documentação interativa fica em `/docs` (local).

### Dicionário de XMLs e MIT 41 (`/api/xml`)
| Método | Rota | O que faz |
|---|---|---|
| GET | `/grupos` | Grupos de movimento (cache de borda) |
| GET | `/buscar?grupo=&busca=` | XMLs de um grupo (biblioteca + contribuições) |
| GET | `/pesquisar?q=&modulo=` | Pesquisa global por código/descrição/nome amigável (módulo: `materiais`, o único com tipos de movimento) |
| PUT | `/cadastro` | `{grupo, arquivo` ou `id, nome, descricao}`: nome amigável e descrição do XML |
| GET | `/regra?grupo=&arquivo=` ou `?id=` | Regra de negócio de um XML |
| POST | `/limpar?grupo=&arquivo=` | Baixa XML da biblioteca higienizado |
| POST | `/limpar-avulso` | Higieniza um XML enviado, sem salvar |
| POST | `/enviar?grupo=` | Contribui um XML (salvo no banco, higienizado) |
| GET | `/baixar-personalizado/{id}` | Baixa contribuição higienizada |
| DELETE | `/personalizado/{id}` | Exclusão reversível de contribuição |
| POST | `/pre-processar-mit41` | PDF da MIT → subprocessos |
| POST | `/sugerir-grupo` | Saída do interpretador → grupo sugerido por movimento |
| POST | `/sugestao-corrigida` | Registra quando o analista escolhe outro grupo |
| POST | `/analisar-mit41` | Análise completa a partir de texto (bruto ou do interpretador) |
| POST | `/analisar-mit41-pdf` | Análise completa a partir do PDF (até 15 MB) |

### CNAB e registro online
| Método | Rota | O que faz |
|---|---|---|
| POST | `/api/cnab/validar-240`, `-240-bb`, `-240-caixa` | CNAB 240 genérico / BB / Caixa |
| POST | `/api/cnab/validar-400`, `-400-bb`, `-400-caixa` | CNAB 400 genérico / BB / Caixa |
| POST | `/api/cnab/corrigir-240` | Corrige só valores fixos do 240 |
| POST | `/api/cnab/traduzir-erro` | Tradução de código de ocorrência |
| POST | `/api/cnab/validar-xml-bb`, `-xml-caixa` | Registro online (API de cobrança) |
| POST | `/api/registro-online/validar-boleto` | Regras universais do boleto |
| POST | `/api/registro-online/validar-caixa-xml` | XML do SIGCB (Caixa) |

### Gerador de DataServer -- tela Cadastro da GUSUARIO (`/api/v1/dataserver`; alias oculto `/api/dataserver`)
| Método | Rota | O que faz |
|---|---|---|
| GET | `/modulos?cliente=` | Módulos, campos, `campo_chave`, opções do cliente e links da planilha |
| GET | `/{chave}/modelo-xlsx?cliente=` | Modelo Excel |
| GET | `/{chave}/modelo-csv` | Modelo CSV |
| POST | `/{chave}/lote` | Valida texto/CSV colado |
| POST | `/{chave}/lote-xlsx` | Valida planilha .xlsx (devolve planilha marcada se houver erro) |
| POST | `/{chave}/validar`, `/{chave}/gerar` | Um registro (formulário) |

### XML de parâmetros / Parâmetros Gerais (`/api/parametros`)
| Método | Rota | O que faz |
|---|---|---|
| GET | `/listar?q=&modulo=&categoria=` | Base fixa + enviados, com contagem por módulo e por categoria |
| POST | `/enviar?modulo=&categoria=&descricao=` | Um XML por chamada (validado; o mesmo arquivo não duplica). Sem módulo, vale o prefixo do código |
| PUT | `/cadastro` | `{chave` ou `id, nome, descricao, categoria, modulos}`: campo vazio volta ao original |
| GET | `/resumo?chave=` ou `?id=` | Parâmetros por página, com tipo, valor e as páginas relacionadas ao nome |
| GET | `/baixar?chave=` ou `?id=` | O arquivo exatamente como foi guardado, com o nome amigável |
| POST | `/baixar-varios` | `{chaves: [...], ids: [...]}` → `.zip` (até 200) |
| DELETE | `/{id}` | Exclusão reversível de um enviado |

### Cadastro de Fórmulas (`/api/formulas`)
| Método | Rota | O que faz |
|---|---|---|
| POST | `/enviar` | Um `.TotvsFormula` por chamada (até 4 MB): cada fórmula vira uma linha; a mesma fórmula não duplica |
| GET | `/listar?q=&aplicacao=&modulo=&no_texto=` | Fórmulas (sem o XML), contagem por sistema, por módulo e de versões; até 500 por resposta |
| GET | `/{id}` | Código, título, sistema, módulos, descrição, texto e dependências |
| PATCH | `/{id}` | `{descricao, modulos}` |
| GET | `/baixar?ids=1,2,3` | Um `.TotvsFormula` com as fórmulas na ordem pedida (até 1000) |
| DELETE | `/{id}` | Exclusão reversível |

### Cadastros em JSON (`/api/cadastros`)
`{tipo}` = `series`, `tipos-documento`, `tributos`, `locais-estoque` ou `grupos-patrimonio` (outro →
404). A configuração de cada tipo (módulo, tabela, DataServer e se ele foi confirmado, chave, campos
de código e nome, classificações sugeridas) fica em `api/_lib/cadastros_json.py`: um tipo novo é uma
entrada em `TIPOS`, uma página de 5 linhas e uma linha em `CADASTROS_JSON` (`app/lib/modulos.ts`).

| Método | Rota | O que faz |
|---|---|---|
| GET | `/tipos` | Os tipos de cadastro e a configuração de cada um |
| POST | `/{tipo}/enviar` | `{arquivo, registros, classificacoes}` (até 2000 registros): tira auditoria e e-mails; registro igual não duplica |
| GET | `/{tipo}/listar?q=&classificacao=&coligada=` | Registros (sem o JSON), contagem por classificação e por coligada; `__sem__` = sem classificação / sem coligada; até 1000 |
| GET | `/{tipo}/registros?ids=1,2` | O JSON dos registros, na ordem pedida (corpo do envio em massa ou download) |
| GET | `/{tipo}/{id}` | Resumo + JSON |
| PATCH | `/{tipo}/{id}` | `{descricao, classificacoes}` |
| DELETE | `/{tipo}/{id}` | Exclusão reversível |

### Módulos e interpretadores MIT 041
| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/modulos` | Os módulos com a contagem de cada biblioteca (parâmetros, fórmulas, XMLs, séries, tipos de documento) |
| GET | `/api/backoffice/{modulo}/referencia` | O que o interpretador procura (seções e conferências) |
| POST | `/api/backoffice/{modulo}/interpretar` | `{texto}` → resultado |
| POST | `/api/backoffice/{modulo}/interpretar-pdf` | PDF (campo `arquivo`, até 15 MB) → resultado. `modulo` = `patrimonio`, `fiscal`, `financeiro` ou `contabil` (outro → 404; arquivo que não é PDF → 400) |

O resultado traz `resumo`, `pontos` (nível, título, detalhe, trecho, página), `secoes` (com
parâmetros relacionados), `dados` do módulo e `escopo`. O documento não é guardado; o log leva só
módulo e contagens.

### Outras
| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/health` | Saúde |
| GET | `/api/log/recentes`, `/api/log/resumo` | Log de uso |

## 4. Banco de dados

| Tabela | Conteúdo |
|---|---|
| `registro_uso` | Ferramenta, ação, detalhes (JSON: contagens, termos de busca, nomes de arquivo), sucesso, data |
| `xml_personalizado` | XMLs contribuídos: original, higienizado, campos zerados, `excluido`/`excluido_em` |
| `grupo_xml` | Grupos do Dicionário de XMLs criados no envio (ex.: `5.2`), além dos fixos de `config.GRUPOS`; código e nome |
| `cliente` | Código, nome, ativo e `config` (JSON por módulo, ex.: `codigos_acesso`) |
| `parametro_personalizado` | XMLs de parâmetros enviados: código (ex.: 04.01), nome, conteúdo original, total de parâmetros, hash, `modulos`, `categoria`, `descricao`, `excluido`/`excluido_em` |
| `formula_totvs` | Uma linha por fórmula: coligada, aplicação, código, título, texto, dependências, `item_xml` (item original), hash do conteúdo, arquivo de origem, `modulos`, `descricao`, `excluido`/`excluido_em` |
| `anotacao_biblioteca` | Nome, descrição, categoria e módulos que o analista cadastrou num item da base fixa (`biblioteca` = `parametros` ou `xml` + `chave`) |
| `cadastro_json` | Um registro de cadastro em JSON (`tipo` = uma das chaves de `cadastros_json.TIPOS`): código, nome, coligada, `registro` (JSON sem auditoria), hash, arquivo de origem, `classificacoes` (separadas por barra vertical), `descricao`, `excluido`/`excluido_em` |
| `impexp_preview` | A imagem `<preview>` dos itens de exportação do RM (igual em todos), guardada uma vez e recolocada no download |

- `criar_tabelas()` roda no startup e é **idempotente**: cria tabelas novas e adiciona colunas que
  faltam (uma consulta ao `information_schema` quando o esquema já está em dia).
- Neon: use a URL *pooled* (`-pooler`); o engine usa `pool_size=2` e `pool_pre_ping`.
- A tabela `cliente` não tem rota de escrita: é mantida por `scripts/cliente_config.py`.

## 5. Segurança

### Site e API
- Sem login: o site é de uso interno e as rotas são públicas.
- **Opcional** (desligado por padrão), só no Gerador de DataServer: `API_KEYS` (chave → cliente; com
  chave, o cliente efetivo é o da chave), `API_EXIGIR_CHAVE=1` (quebra a tela web, que não envia
  chave) e `RATE_LIMIT_POR_MINUTO` (aproximado, por instância). Ver
  [CONFIGURACAO_CONSOLES.md](CONFIGURACAO_CONSOLES.md).
- Uploads com limite de tamanho (PDF 15 MB, texto 2 MB, .xlsx 2 MB com verificação de zip-bomb,
  `.xlsm` recusado). Planilhas lidas em modo somente leitura.
- Nada de credencial no código; `.env` e `*.db` no `.gitignore`.

### Conector RM (`public/conector/conector_rm.py`, versão 2.1)

Rotas do conector:

| Rota | Para quê |
|---|---|
| `GET /ping` | Diagnóstico sem código: versão e se o site que chama é aceito (não revela mais nada) |
| `GET /conector/pareamento` | Código de pareamento, só para a página servida pelo próprio conector (mesma origem) |
| `GET /status` | Versão, bases (com alias e teste sem senha de cada uma), RM instalado na máquina |
| `POST /conector/bases`, `/conector/bases/remover` | Bases adicionadas/removidas pela tela; testadas antes de guardar |
| `POST /rm` | Uma chamada ao RM (GET/POST/PUT/DELETE). Em `/rm`, `/rm/lote` e `/rm/varios`, `cabecalhos` (2.2+) vão ao RM como no Postman (ex.: `CODCOLIGADA`, `Alias`); os de autenticação e destino são recusados; no lote o `CODCOLIGADA` acompanha cada registro |
| `POST /rm/lote` | Um registro por chamada; até 4 ao mesmo tempo (`paralelo`, máx. 8); `se_existir` pular/alterar; `campos_so_inclusao` (ex.: SENHA nunca vai em PUT) |
| `POST /rm/varios` | Várias consultas GET ao mesmo tempo (ex.: "trazer completo") |
| qualquer outra | Página do site oficial (`--site`), buscada e entregue pelo conector |

Desempenho: conexão HTTP(S) com o RM reaproveitada por linha de execução; nova tentativa automática
(até 3, com espera) em falha de rede ou HTTP 502/503/504 — **só GET/PUT/DELETE**; POST nunca é
repetido. Resposta 2xx com `messages[].type == "error"` conta como falha.

| Proteção | Como |
|---|---|
| Só a própria máquina | Escuta em `127.0.0.1`; só atende pelos nomes `127.0.0.1`/`localhost` (contra DNS rebinding) |
| Só a tela autorizada | Página servida pelo conector (mesma origem) ou site em `--origem` (aceita `*` dentro de um nome, para deploys da Vercel) + código de pareamento (`X-Conector-Token`, comparação em tempo constante, guardado em `conector_rm_config.json`) |
| Não é proxy aberto | Só as bases configuradas (`--rm` ou adicionadas pela tela); caminhos só em `/rmsrestdataserver/` e `/api/`; recusa `//`, `://`, `..` e `\`. As páginas vêm só do site oficial (`--site`) |
| Credenciais | Chegam a cada chamada, vão em Basic Auth direto ao RM, nunca gravadas |
| Log | Só método, caminho, status e tempo — sem usuário, senha ou corpo |
| TLS | Verifica certificado; só aceita autoassinado com `--aceitar-certificado-autoassinado` (avisa na janela) |
| Limites | Corpo de entrada 5 MB (upload de planilha pelo site servido: 20 MB), resposta 50 MB (2 MB até a 2.2), lote 500 registros, 300 consultas em `/rm/varios`, timeout configurável |
| RM local | Lê só `HTTPPort` e `DefaultDB` dos `RM.Host*.exe.config` em `C:\totvs\*\RM.Net` (nunca string de conexão) |

### Pontos de atenção conhecidos
- `/api/log/recentes` e `/api/log/resumo` são públicos (expõem termos de busca e nomes de XML).
- `POST /api/xml/enviar` e `DELETE /api/xml/personalizado/{id}` são públicos (a exclusão é
  reversível e registrada no log). O mesmo vale para enviar/excluir em `/api/parametros` e
  `/api/formulas` e `/api/cadastros`.
- Se o site passar a ser acessado por gente de fora do time, priorize um login (ou proteção da
  Vercel) antes de qualquer outra coisa.

## 6. Fluxos de dados

### Análise da MIT 41
```
PDF ─► pdfplumber (texto + tabelas) ─► pre_processador (subprocessos, TO BE/GAP)
     ─► requisitos (frase a frase: estoque, financeiro, fiscal... + evidência)
     ─► matcher (grupo pelo nome) + grupo pelos requisitos (conteúdo vence quando claro)
     ─► analise: compara com regras_xml (índice data/regras_xml.json + contribuições do banco)
     ─► status + ficha (XML-base, ajustes com propriedade do XML, pendências, fluxo)
```
Nada é gravado, exceto o log de uso (contagens).

### Interpretadores MIT 041 (Patrimônio, Fiscal, Financeiro, Contábil)
```
PDF ─► documento.ler_pdf (texto + tabelas, sem cabeçalho/marcadores; títulos pelo sumário e
       pela numeração) ─► Documento (seções, tabelas que continuam na página seguinte)
     ─► comum.conferir_documento (produto, sumário, numeração, sobras de modelo, cópias, escopo)
     ─► <modulo>.interpretar (extrações e regras só do módulo)
     ─► resumo + pontos (nível, trecho, página) + seções (com XML de parâmetros relacionados)
```
Nada é gravado, exceto o log de uso (módulo e contagens).

### Cadastro em lote (GlbUsuarioData)
```
modelo .xlsx (gerado pelo site) ─► cliente preenche ─► /lote-xlsx (valida; planilha marcada)
   ─► registros válidos (JSON) ─► navegador ─► conector local ─► RM (POST/PUT, 1 por chamada,
                                                                  até 4 ao mesmo tempo, pacotes de 25)
                               └► ou JSONL + script PowerShell (Get-Credential)
```
O servidor recebe a planilha, devolve o resultado e descarta. A senha só existe no navegador
(memória) e no conector (durante a chamada).

## 7. Frontend

| Rota | Arquivo |
|---|---|
| `/` | `app/page.tsx` (grade dos módulos + ferramentas "para todos os módulos") |
| `/hub-mit41` | `app/hub-mit41/page.tsx` (Hub MIT 41: interpretador + análise; a tela usa `/api/xml/hub-mit41-pdf`; `/api/xml/hub-mit41` aceita texto) |
| `/buscador-xml` | `app/buscador-xml/page.tsx` |
| `/validador-cnab` | `app/validador-cnab/page.tsx` |
| `/gerador-dataserver` | `app/gerador-dataserver/page.tsx` (Cadastro da GUSUARIO) |
| `/planilha-modelo` | `app/planilha-modelo/page.tsx` (pública, para o cliente) |
| `/evento-contabil-automatico` | `app/evento-contabil-automatico/page.tsx` |
| `/parametros-gerais` | `app/parametros-gerais/page.tsx` |
| `/cadastro-formulas` | `app/cadastro-formulas/page.tsx` |
| `/cadastro-series`, `/cadastro-tipos-documento`, `/cadastro-tributos`, `/cadastro-locais-estoque`, `/cadastro-grupos-patrimonio` | `app/components/BibliotecaCadastros.tsx` (biblioteca de JSON + `PostmanRm` para o envio em massa e para guardar direto a resposta de um GET) |
| `/modulos/[modulo]` | `app/modulos/[modulo]/` (página do módulo: ferramentas e bibliotecas filtradas) |
| `/interpretador-mit041/[modulo]` | `app/interpretador-mit041/[modulo]/Interpretador.tsx` (patrimonio, fiscal, financeiro, contabil) |

Os módulos, as ferramentas de cada um e os links das bibliotecas ficam num lugar só:
`app/lib/modulos.ts` (com `app/components/modulos.tsx` para ícones, filtro de módulos e cards).

Endereços antigos redirecionados em `next.config.mjs`: `/pre-processador-mit41` e `/analise-mit41`
→ `/hub-mit41`; `/conector-rm` → `/evento-contabil-automatico`.

Componentes e utilitários: `app/components/ui.tsx` (peças visuais comuns: `PaginaFerramenta` --
cabeçalho padrão com "← Ferramentas" --, `Secao`, `Aviso`, `Selo`, `BarraProgresso`, `AreaArquivos`
(arrastar e soltar um ou vários arquivos), `erroDaApi` e as classes
`estilo.*` de campo e botão), `app/components/PostmanRm.tsx` (Postman facilitado pelo conector, em 3
etapas -- conexão, requisição, resultado --, usado no Cadastro da GUSUARIO, no Evento Contábil
Automático e nas bibliotecas de cadastros em JSON; anexa vários `.json` de uma vez, escolhidos ou
arrastados), `app/components/AjustesCorpo.tsx` (dentro do PostmanRm: tirar campos, valor igual em
todos, filtrar a seleção, tirar repetidos), `app/lib/registros.ts` (formato do GET do
RM: ler envelope, limpar para envio, chave composta `$_$`, trocar coligada, ajustes do corpo,
divisão em partes para o limite da Vercel, explicar erros do RM),
`app/lib/download.ts` (download de blob), `app/lib/conector.ts` (endereço do conector -- o mesmo da
página quando ela é servida pelo conector --, detecção do modo local, porta e código na sessão da aba;
nunca a senha). O usuário do RM pode ficar lembrado por base no `localStorage`; a senha nunca. Em desenvolvimento, `next.config.mjs` redireciona
`/api/*` para o uvicorn na porta 8000.
