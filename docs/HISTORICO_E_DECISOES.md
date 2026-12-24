# Histórico, decisões e pendências

O que foi construído no Acelerador RM, em que ordem, que decisões foram tomadas (e por quê) e o
que ainda falta validar. Atualizado em 09/12/2026. Os hashes entre parênteses são commits do Git
(`git show <hash>` mostra o detalhe).

## 1. Linha do tempo

### Fase 1 — Fundação (25/08 a 01/09/2026)
- **Buscador de XML** com higienização (zera coligada, filial, fórmulas, séries, códigos de tabela)
  e base de XMLs por grupo de movimento (`4dae96f`, `91b1de7`, `f4073cb`).
- **CNAB 240** estrutural (FEBRABAN) com segmentos A, B, P, Q, R e corretor de valores fixos
  (`d501494`, `73bf58f`); depois segmentos J, J52, N, O, W, Z (FGTS e tributos) e E, T, U
  (`de1a533`, `b649da0`).
- **Banco do Brasil**: tabelas de ocorrências do CNAB 240 (cobrança e pagamentos, 150 códigos) e
  CNAB 400 (`980a663`, `c136a33`, `1438b0c`).
- **Ponte MIT 41**: sugestão de grupo a partir da saída do interpretador (`4dcf68b`).
- **Pré-processador de MIT 41**: subprocessos do PDF, depois com extração pela geometria das
  tabelas, que resolveu o embaralhamento do índice (`fb47a09`, `5c029ce`).
- **Banco Neon** + log de uso + XMLs contribuídos salvos no banco (`07a601e`, `a69531a`, `7684825`).
- **Registro online**: regras universais de boleto; Caixa via XML real do SIGCB (`3951625`, `4277cf9`).
- Incidentes de produção que viraram regra de trabalho: `__init__.py` apagados (`e4de039`) e arquivo
  `bb.py.py` (`6f74eb1`) derrubaram a API inteira → conferir nomes e imports + smoke test.

### Fase 2 — Revisão geral (04/11/2026)
- Criação do **smoke test** e correção dos defeitos achados na revisão (`118edda`, `c9b1f9c`).
- Queda em produção por driver do Postgres → `psycopg2` explícito (`b150f14`).

### Fase 3 — Melhorias e Gerador de DataServer (18 e 19/11/2026)
| Entrega | Commit |
|---|---|
| Pesquisa global por código e descrição no Buscador | `fd3d29b` |
| Exclusão reversível de XML contribuído (com log) | `ec3169b` |
| Desempenho: cache de `/grupos`, log em segundo plano, startup leve, pool do Neon | `9395d23` |
| Matcher da MIT 41: sinônimos com peso, plural, busca aproximada, piso de confiança, testes com MIT real | `339a10e` |
| **Gerador de DataServer** (`GlbUsuarioData`) a partir do JSON real e da tela do RM | `3fb6d90` |
| Modo lote (colar planilha/CSV, até 500 linhas, JSONL + script PowerShell) | `39f31c8` |
| Preparação para escala: API `/api/v1`, segurança opcional, configuração por cliente, versão de schema | `8728a8b` |
| Planilha-modelo: Apps Script (removido) → link de cópia → **modelo Excel gerado pelo site** e página pública | `9cabeb8`, `88155d6`, `d89c4ce`, `a63b818` |
| Validação de `.xlsx` com planilha marcada e saída XML | `a63b818` |

### Fase 4 — MIT 41 + biblioteca e CRUD no RM (19/11/2026)
| Entrega | Commit |
|---|---|
| **Regra de negócio de cada XML** no Buscador (índice pré-calculado) | `af717aa` |
| Leitura do que a MIT pede por movimento, com a frase que justifica | `e0a63d2` |
| Cruzamento MIT x biblioteca: pronto / ajustar / criar + ficha | `d9ae7b8` |
| Tela **Análise da MIT 41** com exportação CSV/Markdown | `8e931ea` |
| **Conector local** para GET/POST/PUT/DELETE no RM | `31c5f56` |
| Tela **Conector RM** (Postman simplificado) | `b23be4a` |
| Envio do lote do Gerador direto ao RM pelo conector | `ce59855` |

### Fase 5 — Formato do GET, Postman facilitado e Hub MIT 41 (25/11/2026)
| Entrega | Commit |
|---|---|
| Planilha e JSON do cadastro de usuário no **formato do GET** (nomes técnicos, ordem do RM, 1/0 e T/F, envelope `messages/length/data`) | `44a9f86` |
| Gerador renomeado para **Cadastro da GUSUARIO**, com envio ao RM pelo Postman facilitado | `7575f2f` |
| Conector 1.1: **várias bases** com nome, chave composta `$_$`, "se já existir: pular/alterar" | `7575f2f` |
| Tela **Evento Contábil Automático** (substitui o Conector RM): puxar, anexar JSON, trocar coligada, enviar | `7575f2f` |
| **Hub MIT 41**: Interpretador + Análise numa tela, PDF lido uma vez | `7575f2f` |
| Conector 1.2: abre com dois cliques (pergunta e guarda a configuração), atalho `.bat`, código de pareamento fixo e copiado | `8a226fc` |
| Conector 1.3: aceita os deploys da Vercel (`acelerador-*-equipe`), `/ping` e diagnóstico na tela | `b09db7c` |
| Conector 1.3.1/1.4: endereço do site sem o caminho da página; `.bat` abre o conector mais novo da pasta; **detecta o RM instalado** (porta e alias) e sugere as bases | `059e36d` |
| **Conector 2.0: serve o Acelerador em `http://127.0.0.1:8765`** (conecta sozinho, sem bloqueio de rede local do navegador), bases do RM adicionadas e testadas pela tela, teste de cada base sem senha, proteção contra DNS rebinding | `b0a7bd3` |

### Fase 6 — Desempenho da conexão e interface (02/12/2026)
| Entrega | Commit |
|---|---|
| SENHA na inclusão de usuário (o RM exige), "Senha inicial", senha nunca em PUT | `06b2319` |
| Conector 2.1: lote em paralelo controlado (4), conexão reaproveitada, nova tentativa em falha passageira (exceto POST), `/rm/varios`, HTTP 200 com erro do RM = falha | `06b2319` |
| Tela de envio em 3 etapas, Testar login, usuário lembrado por base, progresso por pacote com Parar, resumo com tempo | `06b2319` |
| Interface: cabeçalho padrão das páginas, página inicial agrupada com ícones, componentes visuais comuns | `06b2319` |
| Hub MIT 41 só com PDF (área de arrastar e soltar) | `06b2319` |

### Fase 6.1 — Teste de login por base e RM na nuvem (07/12/2026)
| Entrega | Commit |
|---|---|
| **Testar login com base própria** (seletor *Testar na base* e link *testar login* por base); a base recém-adicionada já vem selecionada; mensagem diz base, endereço e o texto do RM (ex.: FE005); aviso de bases com o mesmo endereço | `96e7c7d` |
| RM na nuvem (TOTVS Cloud) validado: REST na raiz, login Basic, sem mudança no conector; guia com o passo a passo | `96e7c7d` |

### Fase 7 — Parâmetros Gerais e Cadastro de Fórmulas (09/12/2026)
| Entrega | Commit |
|---|---|
| **Parâmetros Gerais**: biblioteca de XMLs de parâmetros (base fixa com 30 arquivos do 04.01 + enviados), resumo por página com tipo e valor, envio de vários arquivos, download de um ou vários (.zip) | `fb85646` |
| **Cadastro de Fórmulas**: leitura do formato `.TotvsFormula` do RM, classificação por código, título e sistema, pesquisa (também no texto), ver fórmula com dependências, download de uma ou várias num arquivo só | `fb85646` |
| Componente comum de arrastar e soltar vários arquivos (`AreaArquivos`) | `fb85646` |

### Fase 8 — Expansão BackOffice: módulos, bibliotecas e interpretadores MIT 041 (09/12/2026)
| Entrega | Commit |
|---|---|
| **Navegação por módulo** (Patrimônio, Fiscal, Financeiro, Contábil e Compras, Estoque e Faturamento): página inicial em grade, página de cada módulo com ferramentas e bibliotecas filtradas, `/api/modulos` com contagens | (este commit) |
| **Parâmetros Gerais por módulo e categoria**: base fixa com 279 páginas (Financeiro, Fiscal, Patrimônio, Contábil e 04.01) num catálogo, conteúdo repetido guardado uma vez, nome amigável, descrição/categoria/módulos editáveis pelo time, páginas relacionadas destacadas, envio com módulo e categoria | (este commit) |
| **Fórmulas por módulo**: filtro e contagem por módulo, módulo no envio, descrição editável, aplicação `I` (Patrimonial) | (este commit) |
| **Dicionário de XMLs** (antigo Buscador): nome amigável, descrição editável, filtro por módulo, contribuição de vários arquivos | (este commit) |
| **Interpretadores MIT 041 independentes** para Patrimônio, Fiscal, Financeiro e Contábil, montados sobre as MITs de referência de cada módulo: seções esperadas, dados extraídos, escopo, pontos de atenção com trecho e links para os parâmetros relacionados | (este commit) |

### Fase 9 — Séries e Tipos de documento (17/12/2026)
| Entrega | Commit |
|---|---|
| **Bibliotecas de cadastros em JSON**: Séries (Compras, Estoque e Faturamento) e Tipos de documento (Financeiro), com classificação por etiquetas, pesquisa, download e **envio em massa** pelo Postman facilitado (um POST por registro) | (este commit) |
| **Planilha-modelo da GUSUARIO enxuta** (v3): 9 colunas (`CODUSUARIO`, `NOME`, `CODACESSO`, `DATAINICIO`, `EMAIL`, `STATUS`, `OBRIGAALTERARSENHA`, `DATAEXPIRACAO`, `ULTIMACOLIGADA`), filtro no cabeçalho, mesmo padrão da planilha do Google; o resto vai com o padrão e continua aceito como coluna a mais | (este commit) |
| **Coluna SENHA na planilha da GUSUARIO** (v4): senha inicial só na inclusão, com regra (mínimo 8, maiúscula, minúscula, número, especial, sem espaços) validada na planilha e no site; ignorada numa alteração; mascarada no formulário | (este commit) |
| Corpo do envio aceita vários objetos soltos (`{...},{...}` ou um por linha), não só lista | `2c05373` |

### Fase 10 — Tributos, locais de estoque e grupos de patrimônio (20/12/2026)
| Entrega | Commit |
|---|---|
| **Três bibliotecas de cadastros em JSON** no mesmo padrão de Séries: Tributos (Fiscal, `FisTributoData`), Locais de estoque (Compras, Estoque e Faturamento, `EstLOCData`, código `filial/local`) e Grupos de patrimônio (Patrimônio, `PatGrupoPatrimonioData`) | `03510c4` |
| **Guardar na biblioteca direto do GET**: o resultado do GET na tela de envio tem o botão, sem baixar e subir | `03510c4` |
| **Ajustar os registros antes do envio** em todas as telas do Postman facilitado: tirar campos, valor igual em todos, filtrar a seleção, tirar repetidos | `03510c4` |
| Vários `.json` de uma vez em todas as telas (arrastar para o *Corpo*, resumo do que entrou); arquivo grande guardado em partes na biblioteca | `03510c4` |
| **Cabeçalhos para o RM (conector 2.2)**: aba *Cabeçalhos* no Postman facilitado (`CODCOLIGADA`, `Alias`), padrão `CODCOLIGADA: 1` em locais de estoque, tributos e grupos de patrimônio; no lote o `CODCOLIGADA` acompanha cada registro. Corrige o erro de `EstLOCData` e `FisTributoData` no site (no Postman funcionavam com o cabeçalho) | `196ad75` |
| **Aviso de conector desatualizado** na conexão (versão aberta x a do site), com download e os passos; teste garante que a versão do site e a do `conector_rm.py` andam juntas | `23c0209` |
| **Filtro de coligada** em todas as telas da API (cabeçalho `CODCOLIGADA` + resultado do GET só com a coligada + seleção no corpo) e na lista das bibliotecas | `8cc595a` |
| **Correções de envio de arquivos**: a lista da biblioteca soma em vez de trocar a cada escolha; arquivos em UTF-16 (PowerShell) são lidos; **conector 2.3** devolve respostas de até 50 MB (antes 2 MB, e a consulta grande chegava cortada, sem registros) | `8cc595a` |
| **"Chave duplicada" nos tributos**: com o campo chave vazio o conector não usava o `id` do GET (e o `id` sai do corpo), então a consulta "já existe?" não rodava. Agora a tela descobre os campos chave pelo `id` (`1$_$ICMS` → `CODCOLIGADA,CODTRIBUTO`), avisa quando o campo digitado não bate com ele e explica o 0007 no resultado | `e2f2cc0` |
| **Campo obrigatório que falta na base de destino** (ex.: `NIVELESTOQUE` nos locais de estoque): a tela lê o 0007 "não permite null" e oferece preencher o valor só nos registros que não têm. **Um clique inclui todos**: o "enviar só o primeiro" deixou de vir marcado e virou o botão *Testar com 1* | `37c983b` |
| **Valor inválido na base de destino** ("Valor inválido para o campo Nível de Estoque"): a tela acha a coluna pelo rótulo, busca na base os valores que ela já usa (**Ver valores desta base**) e troca nos selecionados. Aviso de **chave repetida no corpo**, com botão para tirar. O aviso de "Chave duplicada" só aparece com chave duplicada de fato (antes, qualquer 0007) | `35b9a4f` |
| **Número em texto**: aviso de campo com texto e número misturados no *Corpo* (ex.: `"NIVELESTOQUE": "1"` em uns locais e `1` em outros), com **Converter para número**. Era a causa do "NIVELESTOQUE não permite nulls": os locais com o nível em texto falhavam e os com número passavam | `353dab4` |
| **Chave estrangeira com a tabela ligada**: a mensagem diz a restrição e a tabela que falta (ex.: `GFILIAL`) quando o RM repassa o erro do banco; cada linha com erro tem **ver resposta do RM** com o retorno completo (senha mascarada) | `ab635fe` |
| **Carga em lote de XMLs de tipo de movimento** no Dicionário de XMLs: sobe em qualquer ordem, lista na ordem do código (lido do XML), avisos (código repetido, sem código, fluxo para fora do lote) e download de cada XML higienizado com a posição no nome | `f217e29` |
| **Carga em lote vai para o Dicionário**: botão *Adicionar ao Dicionário* guarda todos os XMLs da carga, cada um no grupo do código; o envio de XML deixou de duplicar o mesmo conteúdo no mesmo grupo | `814c413` |
| **Grupo novo no Dicionário de XMLs**: XML de um grupo que não existe (ex.: `5.2.02` → 5.2) cria o grupo (tabela `grupo_xml`), que entra nas abas, na pesquisa, no filtro e na contagem do módulo; todo grupo de tipo de movimento conta como Compras, Estoque e Faturamento; a lista de grupos deixou de ficar em cache | (este commit) |

## 2. Decisões

| Data | Decisão | Por quê | Alternativa descartada |
|---|---|---|---|
| ago/2026 | Regra determinística, sem IA em produção | Resultado auditável, sem custo, sem enviar dado de cliente para fora | IA para interpretar a MIT |
| ago/2026 | Backend como uma função FastAPI na Vercel + Neon | Free tier, deploy simples; banco porque a Vercel não tem disco persistente | Servidor próprio / on-premise |
| ago/2026 | Não gerar remessa CNAB, só validar e corrigir valores fixos | O RM já gera; risco financeiro alto | Gerador de remessa |
| 18/11 | Gerador de DataServer **não** conecta no RM e **não** guarda credencial | Segurança e compliance do cliente | Servidor chamando o RM |
| 19/11 | Planilha-modelo gerada pelo site em Excel; Google Sheets só opcional | Sempre igual ao que o validador espera, sem depender de conta Google | Apps Script (difícil de manter) |
| 19/11 | Análise MIT x XML **sem IA**, por regras com evidência | Mantém o princípio do projeto; cada conclusão mostra a frase da MIT | IA opcional por chave de API |
| 19/11 | CRUD no RM por **conector local**, em **Python** | A Vercel não enxerga o RM do cliente; senha não passa pelo servidor; Python é testável | Navegador chamando o RM (CORS/HTTPS) ou servidor chamando o RM |
| 19/11 | Conector aceita HTTP e HTTPS; autoassinado só com opção explícita | Cada cliente tem um cenário | Aceitar qualquer certificado por padrão |
| 19/11 | Índice de regras dos XMLs pré-calculado (`data/regras_xml.json`) | Ler 35 MB por requisição custaria ~1 s de cold start | Ler os XMLs a cada chamada |
| 19/11 | No cruzamento, o conteúdo da MIT vence o nome quando 2+ dimensões essenciais são conhecidas | "Compra de Material" que escritura e gera contas a pagar é 1.2, não 1.1 | Grupo só pelo nome |
| 19/11 | Frente CNAB adiada | Precisa de arquivos reais de BB e Caixa para testar | Evoluir sem amostras |
| 25/11 | JSON de saída no formato do GET, mas o **envio** leva um registro por chamada, sem `id`, sem `null`, sem credenciais | POST com o envelope do GET deu erro 0007 (restrição); num PUT, `null` apaga o valor no RM | Enviar o JSON do GET como está |
| 25/11 | Antes de um POST, consultar a chave e pular (padrão) ou alterar o que já existe | Evita o 0007 de "já existe" (ex.: `mestre`) | Deixar o RM recusar |
| 25/11 | Várias bases num conector só, por nome (`--rm nome=endereço`) | Puxar de uma base e enviar para outra sem trocar de conector; continua sem ser proxy aberto | Um conector por base |
| 02/12 | Lote em paralelo (4 por vez) e repetição automática só para GET/PUT/DELETE | Ganho de velocidade sem sobrecarregar o RM; repetir um POST poderia duplicar registro | Paralelismo alto; repetir tudo |
| 25/11 | O conector serve o próprio Acelerador (proxy só do site oficial) | O navegador bloqueia/pede permissão para um site HTTPS chamar 127.0.0.1 (e a política da empresa pode negar); página e conector no mesmo endereço eliminam o problema e o código de pareamento | Continuar dependendo da permissão de "rede local" |
| 25/11 | Bases do RM adicionadas pela tela, testadas antes de guardar | Apontar para qualquer base de cliente sem reabrir o conector nem montar comando | Bases só por argumento `--rm` |
| 25/11 | Código de pareamento guardado ao lado do conector (não muda a cada abertura) | Analistas não conseguiam ler o código (janela fechava); a proteção principal continua sendo a origem do site + só 127.0.0.1 | Código novo a cada abertura |
| 25/11 | Nome do DataServer de eventos contábeis editável e lembrado no navegador | Não estava confirmado; a tela serve para qualquer DataServer | Fixar um nome deduzido |
| 07/12 | Testar login escolhe a própria base; base nova vira a de teste e de consulta, **nunca a de envio** | O teste usava a base da requisição (a 1ª da lista): um usuário do cloud foi testado no RM local e parecia senha errada; gravar numa base nova deve ser decisão explícita | Seguir a base do seletor da requisição |
| 09/12 | Fórmulas guardadas item a item, **sem alterar o XML** do item (só a imagem repetida vai à parte e volta igual) | O item tem um `Crc` próprio; mexer no conteúdo poderia fazer o RM recusar a importação. Validado com 8 arquivos reais (644 fórmulas): remontados, saem byte a byte iguais | Gerar o XML de novo a partir das colunas |
| 09/12 | Fórmula repetida = mesmo conteúdo (coligada, aplicação, código, título, texto, dependências), não o item inteiro | Cada exportação grava FileId e data novos: dois arquivos com as mesmas 310 fórmulas não eram reconhecidos como iguais | Comparar o item inteiro |
| 09/12 | Envio de arquivos um por chamada | A Vercel recusa corpo acima de ~4,5 MB | Vários arquivos numa chamada |
| 09/12 | Base fixa de parâmetros no Git (`data/parametros_base/`), como a de XMLs | Escolha do time: a biblioteca já nasce útil | Começar vazia |

| 09/12 | **Um interpretador por módulo**, sem interpretador genérico; só a leitura do PDF e as conferências de forma (sumário, numeração, escopo) são comuns | Pedido do projeto: cada MIT tem estrutura e regras próprias; um genérico vira uma lista de exceções | Interpretador único configurável |
| 09/12 | Base fixa de parâmetros num `catalogo.json` + arquivos por conteúdo | Os analistas exportam o sistema inteiro com o nome da tela que queriam mostrar: 279 páginas são só 32 conteúdos diferentes | Um arquivo por página (279 cópias) |
| 09/12 | Nome/descrição do time numa tabela à parte (`anotacao_biblioteca`), por cima da base fixa | A base fixa vive no Git e não muda pelo site; o time precisa descrever sem deploy | Editar o catálogo pelo site |
| 09/12 | Fórmulas de referência **não** vão para o Git | Os `.TotvsFormula` exportados trazem o usuário da exportação e o CNPJ do cliente; entram pela tela (banco) | Base fixa de fórmulas no repositório |
| 09/12 | MITs de referência **não** vão para o Git; testes dos interpretadores com MIT sintética | As MITs trazem dados reais de clientes | Usar trechos reais nos testes |
| 09/12 | DIRF tratada como extinta (aviso no Fiscal) | Substituída pela EFD-Reinf/eSocial a partir de 2025; MIT que ainda a cita precisa de revisão | Aceitar DIRF sem aviso |
| 09/12 | **Compras, Estoque e Faturamento é um módulo só** (`materiais`); chaves e links antigos (`compras`, `estoque`, `faturamento`) redirecionam | É um produto só no RM (mesmos parâmetros 04.xx, fórmulas T e tipos de movimento); três módulos repetiam o mesmo conteúdo | Três módulos separados |
| 17/12 | Inclusão de usuário com `OBRIGAALTERARSENHA`/`ACESSONET` em T/F e `NUMLOGININVALIDO = 0`, `ULTIMACOLIGADA = 1` quando faltam; senha tirada das respostas do RM | A carga dava 0007 (non-null) e o POST só passou com esses campos; o RM devolve a senha criptografada, que reenviada viraria a senha literal | Formato 1/0 deduzido e envio só com os campos da planilha |
| 17/12 | Séries e tipos de documento numa tabela só (`cadastro_json`, com `tipo`), JSON guardado sem auditoria e sem e-mail | Os dois são JSON do REST com o mesmo fluxo (subir, classificar, enviar); um tipo novo é uma linha em `cadastros_json.py`. A biblioteca é do time inteiro: usuário e e-mail do cliente não ficam nela | Uma tabela e uma tela por cadastro |
| 17/12 | Modelo da GUSUARIO com 9 colunas, não com os 26 campos do GET | O cliente não sabe preencher os campos de rede, Fluig, redes sociais e OIDC; os padrões (ACESSONET = T, IGNORAR... = F, OIDC = 0) já servem. A leitura continua aceitando todos | Modelo com todos os campos, na ordem do GET |
| 17/12 | **Senha inicial na planilha** (revê a decisão de nunca pedir senha) | O time precisa de senha por usuário na carga; o RM exige SENHA para incluir. Fica só na inclusão, com regra, nunca em log nem no banco, e a planilha é lida em memória | Uma senha inicial só, digitada na tela, para todos |
| 20/12 | Tributos e grupos de patrimônio com **campo chave vazio** (usa o `id` do GET); locais de estoque com `CODCOLIGADA,CODFILIAL,CODLOC` | Os DataServers foram informados pelo time, mas a chave das tabelas de tributo e de grupo patrimonial não foi conferida; o `id` que o próprio GET devolve é a chave certa por definição. A de `TLOC` é a conhecida | Chutar os campos da chave |
| 21/12 | Campo chave vazio = **descoberto na tela pelo `id` do GET** e mandado ao conector como campos | Sem conector novo para o analista baixar; o `id` do RM é a chave por definição | Mandar o `id` de cada registro ao conector (exigiria conector 2.4) |
| 24/12 | Carga de XMLs de movimento: **ordem pelo código**, só a lista na tela (sem .zip), XMLs sempre higienizados, nada guardado | Pedido do analista; a importação da parametrização de tipo de movimento é pelo RM desktop (não há REST conhecido para ela). Fluxo para um código maior é o normal e vira só uma nota | Ordenar pelo fluxo (destino antes); entregar um .zip numerado |
| 24/12 | A carga entra no Dicionário por **um botão** (todos de uma vez), não sozinha ao soltar os arquivos | A biblioteca é de todo o time e guarda também o XML original: subir um arquivo errado não deve publicá-lo sem um clique | Guardar automaticamente ao subir |
| 24/12 | Grupo que não existe é **criado no envio**, com nome padrão "Movimentos do tipo X.Y"; só código no formato `N.N` (texto qualquer continua recusado) | Pedido do analista (ex.: 5.2 "Baixa para Uso e Consumo" era recusado); os fixos continuam no código porque têm pasta da base | Recusar e pedir para criar o grupo no código |
| 21/12 | Filtro de coligada no **resultado** (na tela), além do cabeçalho `CODCOLIGADA` | O contexto da coligada não garante que o RM devolva só a coligada pedida; o `filter=` do REST não foi confirmado. Filtrar o que chegou é certo e não depende do DataServer | Confiar só no cabeçalho ou montar `filter=` sem confirmação |
| 20/12 | Cabeçalhos livres para o RM, com lista de proibidos, em vez de só um campo de coligada | O Postman do time usa `CODCOLIGADA` e `Alias`; outros DataServers podem pedir outro contexto. O conector recusa os que mexem em autenticação e destino (`Authorization`, `Host`, `Proxy-*`...) e quebra de linha no valor | Só `CODCOLIGADA` fixo |
| 20/12 | Ajustes do corpo no PostmanRm (vale para todas as telas), não em cada biblioteca | O mesmo problema (JSON de outra base fora do ponto) aparece em todo DataServer; um lugar só para manter | Ajustes próprios por cadastro |
| 09/12 | Biblioteca de parâmetros se chama **Parâmetros Gerais** só em Compras, Estoque e Faturamento; nos demais módulos, **XML de parâmetros** | "Parâmetros Gerais" é o nome da tela no RM de materiais; nos outros módulos o termo confunde com a seção da MIT | Mesmo nome em todos |

## 3. Pendências

### Expansão BackOffice (pedidas ao time)
- **Fórmulas por módulo**: carregar na biblioteca as fórmulas das pastas de cada módulo **pela tela**
  (Cadastro de Fórmulas, escolhendo o módulo). Não foram para o Git porque trazem usuário e CNPJ.
- **Cadastro/importação da GUSUARIO (item 7)**: o código atual passa nos testes e no lote fictício;
  falta a mensagem de erro (ou o arquivo) do caso que falha para reproduzir.
- **Revisão da MIT 006 (item 8)**: falta receber a MIT 006 e os pontos do Nikson.
- **Nomes e categorias** dos parâmetros foram revisados automaticamente (acentos, abreviações) e as
  descrições estão vazias: o time completa pelo botão *Descrever*.
- **Interpretadores**: calibrados com uma MIT de referência por módulo; testar com outras MITs reais
  (de outros clientes e analistas) e ajustar falsos positivos. Na Vercel, um PDF grande leva de 2 a
  9 s (medido localmente); conferir o tempo e o limite da função em produção.

### Precisa de validação em ambiente real (homologação)
- **Fórmulas**: importar no RM um `.TotvsFormula` baixado da ferramenta com várias fórmulas de
  arquivos diferentes (os itens são os originais; falta a confirmação no RM). Letras de aplicação
  além de T e D (Financeiro, Contábil...) ainda não vistas em arquivo real.
- **REST do RM**: formato das URLs (`/rmsrestdataserver/rest/<DataServer>/<chave>`), chave composta,
  filtro (`filter=`), comportamento do PUT e autenticação Basic. Deduzidos do JSON de exemplo; o
  caminho é editável na tela.
- **Eventos contábeis**: nome do DataServer, se o POST aceita as tabelas filhas (`TITMEVCDB`/`TITMEVCCR`)
  no mesmo corpo e o comportamento do GET por chave inexistente (usado no "se já existir").
- **GlbUsuarioData**: `DIASEXPSENHA` (inteiro), tamanhos máximos dos campos, aba "Segurança" da tela
  do RM (não coberta). Confirmado em 12/2026 num POST real: `OBRIGAALTERARSENHA` e `ACESSONET` em
  T/F; inclusão exige `SENHA`, `NUMLOGININVALIDO` e `ULTIMACOLIGADA`. Falta saber qual desses é
  de fato obrigatório (todos vão juntos) e conferir o login com a senha inicial.
- **Séries e tipos de documento**: nome dos DataServers (sugerido `FinTDOData` para `FTDO`; o de
  `TSERIE` não foi encontrado), campos chave e se o POST aceita o JSON do GET como veio.
- **Tributos, locais de estoque e grupos de patrimônio** (`FisTributoData`, `EstLOCData`,
  `PatGrupoPatrimonioData`): se o POST aceita o JSON do GET como veio (tabelas filhas, campos que o
  RM gera), os campos da chave de tributo e de grupo e os nomes dos campos de código
  (`CODTRIBUTO`, `CODGRUPOPATRIMONIO`; sem eles a lista mostra o `id`).
- **Saída XML do Gerador**: formato inferido do padrão DataSet do RM.
- **Modelo Excel**: abrir no Excel real e conferir listas entre abas, recusa de data inválida e
  proteção do cabeçalho.
- **Teste de lote**: `docs/exemplos/cadastro_usuarios_ficticio.xlsx` deve dar 27 válidos e 3 com erro.

### Significados deduzidos (conferir com documentação TOTVS)
- Nomes das classificações de tipo de movimento (`04.04.xx`, `04.06.xx`, `04.08.xx`, `04.09`).
- Fases do orçamento (`T` solicitação, `M` pedido, `A` realizado; `D` estorna).
- Saldos além do Saldo 2 (ex.: A3 em pedidos, A10 em requisições).
- Nome das abas em "Onde mexer" (a propriedade do XML é exata).

### Biblioteca de XMLs (conferir)
- "Entrada por Transferência" (`3.1.03`) está com efeito **diminui** no estoque.
- "Baixa de Material do Estoque" e "Requisição de Material" estão no grupo **1.1** (esperado 4.1).
- Grupos esperados dos casos em `tests/casos_mit41/casos.py` são classificação do analista
  (ex.: Devolução de Compra → 2.2): revisar.

### Evoluções planejadas
- **CNAB BB e Caixa** (adiada): auditar cobertura de todos os contextos (240/400, remessa/retorno,
  registro online), criar testes com arquivos reais anonimizados e padronizar "onde está o erro +
  como corrigir", preparando a entrada de outros bancos.
- **Calibrar a leitura da MIT** com o texto TO BE de MITs reais (anonimizadas).
- **Novos módulos do Gerador**: Educacional (plano feito, não implementado), Tipos de Documento.
  Eventos contábeis já têm o Postman facilitado (sem planilha).
- **Segurança**: login (ou proteção da Vercel) antes de abrir o site para fora do time — hoje
  `/api/log/*`, envio e exclusão de XML contribuído são públicos.
- Limpeza: `estrutura.txt` é uma listagem antiga de arquivos de outra máquina, sem uso.
