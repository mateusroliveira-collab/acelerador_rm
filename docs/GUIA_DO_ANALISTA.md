# Guia do analista

Como usar cada tela do Acelerador RM no dia a dia de uma implantação. Nenhuma ferramenta usa IA:
cada resultado mostra de onde veio (trecho da MIT, parâmetro do XML, linha e posição do arquivo).
Quando a ferramenta não tem certeza, ela diz — e a palavra final é sempre sua.

**Navegação por módulo.** A página inicial mostra os módulos do BackOffice: Patrimônio, Fiscal,
Financeiro, Contábil e Compras, Estoque e Faturamento (este é **um módulo só**, como no RM). Ao
abrir um módulo você vê as ferramentas dele e as bibliotecas já filtradas (ex.: *XML de parâmetros
— Fiscal*, *Fórmulas do Fiscal*). As
bibliotecas guardam o filtro no endereço (`?modulo=fiscal`): dá para mandar o link para um colega.

Sumário:
1. [Hub MIT 41](#1-hub-mit-41)
2. [Dicionário de XMLs](#2-dicionário-de-xmls)
3. [Validador de CNAB e registro online](#3-validador-de-cnab-e-registro-online)
4. [Cadastro da GUSUARIO](#4-cadastro-da-gusuario)
5. [Evento Contábil Automático e o conector](#5-evento-contábil-automático-e-o-conector)
6. [XML de parâmetros e Parâmetros Gerais](#6-xml-de-parâmetros-e-parâmetros-gerais)
7. [Cadastro de Fórmulas](#7-cadastro-de-fórmulas)
8. [Interpretadores MIT 041 por módulo](#8-interpretadores-mit-041-por-módulo)
9. [Cadastros em JSON (séries, tipos de documento, tributos, locais de estoque, grupos de patrimônio)](#9-cadastros-em-json)
10. [Dúvidas frequentes](#10-dúvidas-frequentes)

---

## 1. Hub MIT 41

**Tela:** `/hub-mit41` (os endereços antigos `/pre-processador-mit41` e `/analise-mit41` levam para
cá) · **Entrada:** o PDF da MIT 41 (com texto selecionável, não escaneado, até 15 MB) — arraste
para a área da tela ou clique para escolher.

Junta o antigo Interpretador e a antiga Análise: o PDF é lido **uma vez** e a tela mostra duas abas.

- **Movimentos x biblioteca** (principal): status de cada movimento (pronto / ajustar / criar / sem
  dados), ficha, XML-base e ajustes — detalhes abaixo. Ao abrir um movimento, o quadro **Na MIT**
  mostra o subprocesso como está escrito: processo relacionado, **AS IS**, **TO BE** e **GAP** (o
  GAP também aparece como etiqueta na lista). Se os sinais do texto apontarem para outro grupo,
  aparece como "outra leitura de grupo".
- **Todos os subprocessos**: a tabela do interpretador, inclusive o que não é movimento, com o
  status da análise ao lado. *Ver ficha e XML-base* pula para o movimento.
- **Copiar para o Dicionário de XMLs**: o texto `[INICIO_MOVIMENTO]...` que a caixa do Dicionário lê.
- **Exportar** CSV ou relatório Markdown (já com processo relacionado, AS IS, TO BE e GAP).

O índice de subprocessos é lido pela geometria das tabelas do PDF (mais confiável que o texto
corrido). Documento escaneado (imagem) não tem texto e é recusado.

### Como a análise funciona


Para cada movimento a ferramenta:
1. lê o **TO BE** e o **GAP** (o AS IS descreve o processo atual e fica de fora);
2. conclui o que a MIT pede — estoque (aumenta/diminui/transfere/nenhum), financeiro (a pagar/a
   receber/nenhum), escrituração fiscal, natureza da nota, NF-e, NFS-e, orçamento, contabilização,
   aprovação, geração de contrato — guardando **a frase da MIT** que justifica cada conclusão;
3. define o grupo (1.1 a 4.1): pelo nome e, quando a MIT descreve o comportamento com clareza,
   **o conteúdo vence o nome** (uma "Compra de Material" que escritura, dá entrada no estoque e gera
   contas a pagar é 1.2);
4. compara com a **regra de negócio** de cada XML da biblioteca (e das contribuições) e com o nome.

Resultado por movimento:

| Status | Significado | O que fazer |
|---|---|---|
| **Pronto** | Há XML sem divergência e com evidência (nome parecido ou 2+ regras batendo) | Baixe o XML-base higienizado |
| **Ajustar** | Há XML-base, mas 1–2 parâmetros divergem, ou o XML certo está em outro grupo | Siga a tabela de ajustes |
| **Criar** | Nada parecido; a ficha indica o XML mais próximo como base | Siga a ficha e confirme com o cliente |
| **Sem dados** | Não é tipo de movimento (cadastro) ou a MIT não detalha | Verifique na MIT |

A **ficha** de cada movimento traz: grupo, código sugerido (próximo livre na biblioteca — use a
numeração do cliente), XML-base com botão de download higienizado, o que a MIT pede, a tabela de
**ajustes** (MIT pede × XML faz × onde mexer, com a propriedade exata do XML e a frase da MIT), o
que **confirmar com o cliente** (o que a MIT não diz) e o **fluxo** (de qual movimento vem, para
qual segue).

Exporte em **CSV** (abre no Excel) ou **relatório Markdown** para compartilhar.

Cuidados:
- Se a MIT se contradiz ("não gera financeiro" e depois "gera contas a pagar"), o item fica
  **contraditório** e as duas frases aparecem — decida você.
- "Onde mexer" usa a propriedade **exata** do XML; o nome da aba da parametrização foi deduzido.
- A qualidade depende da MIT: quanto mais o TO BE descreve o comportamento, melhor o resultado.

---

## 2. Dicionário de XMLs

**Tela:** `/buscador-xml` · **Base:** ~130 XMLs de tipos de movimento em 6 grupos (1.1 a 4.1).
Todos os grupos pertencem ao módulo Compras, Estoque e Faturamento. Quando chega um XML de um grupo
que o dicionário não tem (ex.: `5.2.02` → grupo **5.2**), o grupo é **criado** com o nome
"Movimentos do tipo 5.2" e passa a aparecer nas abas, na pesquisa e na contagem do módulo.

| Grupo | O que é |
|---|---|
| 1.1 | Pedido/solicitação de compra (sem efeito fiscal) |
| 1.2 | Nota fiscal de entrada |
| 2.1 | Pedido de venda / orçamento (sem efeito fiscal) |
| 2.2 | Nota fiscal de saída |
| 3.1 | Transferência entre filiais/locais |
| 4.1 | Movimento interno de estoque |

O que dá para fazer:
- **Pesquisa global** por código (`1.2.01` ou `1201`) ou descrição, sem acento, em todos os grupos.
- **Regra de negócio** (botão em cada XML): o que o movimento faz, lido dos parâmetros do XML.
  Exemplo para uma NF de compra: *Classificação 04.06.05 · Estoque: aumenta · Financeiro: a PAGAR ·
  Escritura nos livros fiscais · CFOP 1.556 / 2.900 · Contabiliza*.
  Inclui orçamento, aprovação, NF-e/NFS-e, geração de contrato e para quais movimentos segue no fluxo.
- **Limpar e baixar**: devolve o XML **higienizado**, com os campos que amarram o XML ao ambiente
  de origem zerados (coligada, filial, fórmulas, séries, códigos de tabela), pronto para importar
  em outro cliente.
- **Ponte MIT 41**: cole a saída do interpretador e veja o grupo sugerido para cada movimento,
  com os sinais que levaram à sugestão. Se escolher outro grupo, a correção é registrada (melhora
  o matcher).
- **Limpar um XML seu** (avulso): higieniza e devolve na hora, sem salvar nada.
- **Carga em lote: ordem de importação**: suba vários XMLs de tipo de movimento em qualquer ordem
  (escolher ou arrastar, quantas vezes quiser). A lista sai ordenada pelo código
  do movimento lido do XML (`1.1.01`, `1.1.02`, ..., `1.1.10`, ..., `4.1.xx`), com o nome e para quais
  movimentos cada um segue no fluxo. **Baixar limpo** em cada linha devolve o XML higienizado com a
  posição no nome (`001 - 1.1.01 - Requisição de Material_LIMPO.xml`), para a pasta ficar na ordem de
  importar no RM. Avisos: código repetido no lote, XML sem código (usa o do nome do arquivo) e fluxo
  para um movimento que não está no lote. Seguir para um código maior é o normal no RM; se ao
  importar o RM recusar o vínculo com um movimento que ainda não existe, importe o de destino antes.
  **Copiar a lista** leva a ordem para uma planilha. **Adicionar ao Dicionário** guarda todos na
  biblioteca de uma vez, cada um no grupo do seu código (`1.1.01` → grupo 1.1; grupo que não existe,
  como o 5.2, é criado), e cada linha mostra
  se entrou, se já estava lá ou o erro. O mesmo XML no mesmo grupo não duplica (vale também para o
  *Contribuir com a base*). Até clicar, nada é guardado.
- **Nome amigável e descrição**: cada XML mostra um nome em português legível (o nome técnico
  continua visível). **Descrever** permite corrigir o nome e escrever para que serve o movimento;
  vale para todo o time. Apagar o campo volta ao nome automático.
- **Contribuir com a base**: envia um ou vários XMLs bons para a biblioteca compartilhada (fica
  no banco). Contribuições podem ser excluídas (exclusão reversível, fica registrada).

Limites da regra de negócio: alguns significados foram **deduzidos** comparando os 132 XMLs da
biblioteca, não lidos de documentação TOTVS — o nome das classificações (ex.: `04.06.01` =
Solicitação de compra), as fases do orçamento (T/M/A) e os saldos além do Saldo 2. Estão marcados
como deduzidos no código.

---

## 3. Validador de CNAB e registro online

**Tela:** `/validador-cnab`.

| Opção | O que valida |
|---|---|
| Genérico CNAB 240 | Estrutura FEBRABAN: header/trailer de arquivo e lote, segmentos (A, B, J, J52, N, O, P, Q, R, T, U, W, Z, E...) |
| Banco do Brasil / Caixa — CNAB 240 | Estrutura + regras do banco + dicas de onde corrigir no RM |
| Genérico CNAB 400 | Tamanho de linha e registros 0/1/9 |
| Banco do Brasil (CBR641/643) / Caixa (SIGCB) — CNAB 400 | Layout do banco; remessa ou retorno detectado sozinho |
| Registro online BB / Caixa | Dados da API de cobrança (Caixa: XML do SIGCB) |

Cada erro traz **linha, posição inicial e final, campo, valor encontrado e sugestão de onde
corrigir no RM**. O corretor do CNAB 240 só corrige valores **fixos** (ex.: tipo de registro) —
nunca dado de negócio (valor, vencimento, documento).

O validador de boleto (registro online) aplica regras universais: dígito de CPF/CNPJ, datas
(vencimento não antes da emissão), desconto não maior que o título e **multa máxima de 2%** (CDC,
art. 52 §1º).

> Próxima evolução planejada (adiada): cobrir todos os contextos de BB e Caixa com testes
> automatizados a partir de arquivos reais e padronizar o "como corrigir". Ver
> [HISTORICO_E_DECISOES.md](HISTORICO_E_DECISOES.md#3-pendências).

---

## 4. Cadastro da GUSUARIO

**Tela:** `/gerador-dataserver` (Cadastro da GUSUARIO) · **DataServer:** `GlbUsuarioData`.

### Em lote (principal)
1. Preencha **Cliente** (opcional): com cliente cadastrado, a lista de *Código de Acesso* vem com os
   códigos dele.
2. **Baixar modelo Excel (.xlsx)** e entregue ao cliente — ou use **Copiar link para o cliente**
   (página pública `/planilha-modelo`). O modelo tem listas, validação de data/e-mail e cabeçalho
   protegido. Detalhes: [PLANILHA_MODELO.md](PLANILHA_MODELO.md).
3. Quando o cliente devolver: **Enviar planilha preenchida** (.xlsx ou CSV), ou cole as linhas, e
   clique **Validar lote** (até 500 linhas).
4. Com erros: **Baixar planilha marcada** (células em vermelho com comentário e aba "Erros"), ou
   copie/baixe o relatório, e devolva ao cliente.
5. Com registros válidos, escolha como carregar:
   - **Enviar ao RM** — recomendado: o "Postman facilitado" (ver [seção 5](#5-evento-contábil-automático-e-o-conector))
     já vem com os usuários no corpo; conecte, informe usuário/senha do RM e clique **Incluir**;
   - **JSONL + script PowerShell** (pede usuário/senha com `Get-Credential`);
   - **JSON (formato do GET)** — igual ao retorno do GET do RM (`messages`, `length`, `data`, com
     todas as chaves na mesma ordem; o que não foi preenchido sai `null`) — ou **XML** (formato
     inferido, *a validar em homologação*).

O envio ao RM (conector e JSONL) leva **um registro por chamada, só com os campos preenchidos**: num
PUT, um `null` apagaria o valor que já está no RM.

### Formulário (um usuário)
Preencha os campos e clique **Validar e gerar prévia**: a prévia sai no formato do GET e o quadro
**Enviar ao RM** já vem com o usuário. Para mandar por fora (curl, Postman), use **Baixar corpo do
envio**.

### Erro 0007 ("Falha ao ativar restrições... non-null, unique ou foreign-key")
O RM recusou por uma restrição do banco. Causas comuns:
1. **"Chave duplicada": o usuário já existe** (ex.: `mestre`) e foi enviado como inclusão. O envio
   pela tela consulta antes e **pula** quem já existe (ou **altera**, em *Opções de envio*).
   Essa consulta usa o **Campo(s) chave**. Vazio (tributos, grupos de patrimônio, séries), a tela
   descobre os campos pelo `id` que o GET devolve (`1$_$ICMS` → `CODCOLIGADA,CODTRIBUTO`) e mostra
   abaixo do campo. Se o campo chave digitado não bater com esse `id`, aparece um aviso com o botão
   **Usar**: com a chave errada a consulta não acha o registro e o POST volta "Chave duplicada".
2. **"non-null": faltou um campo que a inclusão exige.** Num RM real, o usuário novo só foi gravado
   com `SENHA`, `OBRIGAALTERARSENHA` e `ACESSONET` em `T`/`F`, `NUMLOGININVALIDO` e
   `ULTIMACOLIGADA`. A tela já manda todos: a senha vem da coluna `SENHA` da planilha ou, se vazia, da
   **Senha inicial** (*Opções de envio*),
   `NUMLOGININVALIDO = 0` e `ULTIMACOLIGADA = 1` entram sozinhos quando faltam.
3. **Um código ligado não existe nessa base** — no cadastro de usuário, o `CODACESSO`.
4. **O JSON do GET foi enviado inteiro num POST** (`messages`/`data`, com `id` e `"SENHA": null`).
   A tela separa os registros e manda um por chamada, sem `id` e sem `null`.

**Vários usuários de uma vez:** o REST do RM recebe um usuário por POST, então quem repete a chamada
é a tela. Cole todos no *Corpo* (lista `[ {...}, {...} ]`, envelope do GET, ou objetos um depois do
outro, separados por vírgula ou um por linha). O contador da aba mostra quantos ela leu, e o envio
faz um POST por usuário, com o resultado de cada um. Uma `SENHA` dentro do registro vale só para
aquele usuário; quem vier sem ela recebe a **Senha inicial**.

**Senha na planilha (coluna `SENHA`).** Senha inicial de cada usuário novo: mínimo 8 caracteres,
com maiúscula, minúscula, número e caractere especial, sem espaços. A planilha recusa fora da regra
e o site confere de novo (o erro diz o que falta, sem mostrar a senha). Só vale para **incluir**:
numa alteração a coluna é ignorada. Mantenha `OBRIGAALTERARSENHA` = T para o usuário trocar no
primeiro acesso. A planilha preenchida tem senhas: peça ao cliente que envie por canal seguro e
apague depois da carga. No formulário e na prévia a senha aparece mascarada; no *Corpo* do envio ela
aparece como está (é o que vai para o RM).

O que o gerador **nunca** faz: gerar senha, guardar a planilha ou preencher campos controlados pelo RM. Teste de exemplo:
`docs/exemplos/cadastro_usuarios_ficticio.xlsx` (30 usuários fictícios; esperado 27 válidos e 3 com
erro nas linhas 6, 12 e 20).

---

**No Postman (ou SOAP UI):** o corpo do POST/PUT é **um registro só**, sem `messages`/`data`, sem
`id` e sem campos `null`. Inclusão (POST em `/rmsrestdataserver/rest/GlbUsuarioData`), no formato
que um RM real aceitou:
```json
{
  "CODUSUARIO": "ana.silva",
  "NOME": "Ana Paula Silva",
  "CODACESSO": "Acesso01",
  "STATUS": 1,
  "DATAINICIO": "2026-12-17T00:00:00-03:00",
  "IGNORARAUTENTICACAOLDAP": "F",
  "EMAIL": "ana.silva@exemplo.com",
  "OIDC_ENABLED": 0,
  "SENHA": "<senha inicial>",
  "OBRIGAALTERARSENHA": "T",
  "ACESSONET": "T",
  "NUMLOGININVALIDO": 0,
  "ULTIMACOLIGADA": 1
}
```
Alteração (PUT em `.../GlbUsuarioData/ana.silva`): o mesmo corpo **sem** `SENHA`,
`NUMLOGININVALIDO` e `ULTIMACOLIGADA` (um PUT com `"SENHA": null` tenta apagar a senha → 0007).
A resposta do RM traz a `SENHA` **criptografada**: nunca reenvie esse valor (ele viraria a senha
literal). A tela tira a senha das respostas que mostra e de "usar a resposta como corpo".
Na tela, *Opções de envio > Ver como o primeiro registro vai ser enviado > Copiar corpo* dá esse
corpo pronto.

## 5. Evento Contábil Automático e o conector

**Tela:** `/evento-contabil-automatico` (o endereço antigo `/conector-rm` leva para cá) · Um
**Postman facilitado** para o REST DataServer, focado nos eventos contábeis: consulta numa base,
junta com arquivos JSON de outros lugares e envia para a base que você quiser — sempre no formato
JSON do GET do RM. O mesmo quadro aparece no Cadastro da GUSUARIO.

Por que um conector: o site roda na nuvem e não enxerga o RM do cliente (rede interna/VPN). O
conector é um pequeno programa Python que roda na sua máquina e repassa as chamadas.

### Como conectar (conector 2.x)
1. Tenha **Python 3.9+** instalado (nada mais para instalar).
2. Baixe o `conector_rm.py` (link na tela de envio) e dê **dois cliques** nele.
3. Na primeira vez, se houver RM instalado no seu computador, ele mostra as instalações achadas
   (endereço e alias) e pergunta "Usar estas bases?" — Enter. Sem RM local, ele abre sem base.
4. O conector **abre o navegador sozinho** em `http://127.0.0.1:8765`: é o Acelerador completo,
   servido pelo conector. A tela de envio já aparece **conectada** — sem código de pareamento, sem
   porta e sem bloqueio de "rede local" do navegador.
5. **Bases de clientes:** no quadro de conexão, *Nome da base* + *Endereço do RM* →
   **Adicionar base do RM**. O conector testa se o RM responde nesse endereço (sem senha) antes de
   guardar e mostra o resultado em cada base (bolinha verde/vermelha + motivo). Base em VPN: conecte a
   VPN antes. As bases ficam guardadas para as próximas vezes; *remover* tira só do conector.
6. Informe usuário e senha do RM (ficam só na memória da aba), escolha a base em **Testar na base**
   e clique **Testar login** — ou use o link *testar login* na linha da base, na lista. A tela
   consulta o seu próprio cadastro naquela base e diz **em qual base e endereço** testou e o que o RM
   respondeu (ex.: `[FE005] Usuário ou Senha inválidos`, ou que falta permissão). Uma base recém-
   adicionada já vem selecionada para o teste e para a consulta; depois de um login OK, as consultas
   vão para a base testada. A **base de envio nunca muda sozinha**. O usuário fica lembrado por base;
   a senha nunca.

**Endereço da base** = servidor do RM + porta HTTP do serviço (a do REST): linha `HTTPPort` do
`RM.Host.Service.exe.config`, na pasta `RM.Net` da instalação (padrão 8051). Exemplos:
`http://localhost:8051` (RM no seu computador), `https://rm.cliente.com.br:8051` (servidor do
cliente). **Alias (banco):** não se informa — é o `DefaultDB` do serviço do RM; a tela mostra o alias
das bases locais. Duas bases com o mesmo endereço aparecem com o aviso *mesmo endereço de outra
base*: são o mesmo RM, pode remover uma.

### RM na nuvem (TOTVS Cloud)
Funciona como uma base de cliente qualquer, desde que o REST esteja acessível da sua máquina.
Validado em 12/2026 num ambiente `https://<ambiente>.rm.cloudtotvs.com.br:8051`: REST publicado na
raiz e login usuário/senha (Basic), sem ajuste no conector.

- **Endereço:** o que o cliente/TOTVS passar, até a porta. Se vier com caminho (ex.: `.../wsupdate/`,
  que é o serviço de atualização do RM), pode colar assim: o conector corta o caminho.
- **Usuário:** tem de ser **desse ambiente** (o login do seu RM local não vale lá) e ter **senha do
  RM** — usuário que entra só por OIDC/TOTVS Identity não loga pela API. Peça um usuário de
  integração, sem OIDC, com permissão no DataServer.
- **Teste rápido sem a ferramenta** (PowerShell, sem senha): 401 = REST publicado e alcançável;
  tempo esgotado/não conecta = rede (IP não liberado ou VPN).
  ```powershell
  [Net.ServicePointManager]::SecurityProtocol = 'Tls12'
  try { (Invoke-WebRequest "https://ENDERECO:8051/rmsrestdataserver/rest/GlbUsuarioData" -UseBasicParsing -TimeoutSec 15).StatusCode }
  catch { if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { $_.Exception.Message } }
  ```
- Ambiente de cliente costuma ser **produção**: comece só com GET e confirme com o cliente antes de
  gravar.

Para conferir se o conector está no ar: `http://127.0.0.1:8765/ping`. Não teste na porta do RM
(ex.: `localhost:8051`): a página inicial do RM fica em branco mesmo.

> O site na Vercel continua funcionando com o conector (código de pareamento + "Como abrir o
> conector"), mas depende da permissão de "rede local" do navegador, que a política da empresa pode
> bloquear. **Prefira abrir pelo conector** (`http://127.0.0.1:8765`).

<details><summary>Modo antigo (site na Vercel + atalho .bat)</summary>

1. Tenha **Python 3.9+** instalado (nada mais para instalar).
2. **RM instalado no seu computador?** Deixe as bases em branco: ao abrir, o conector (1.4+) procura o
   RM em `C:\totvs\<instalação>\RM.Net` (arquivo `RM.Host.Service.exe.config`: `HTTPPort` = porta do
   REST, `DefaultDB` = alias), mostra uma base por instalação com o alias e pergunta "Usar estas
   bases?". Exemplo numa máquina com duas instalações:
   ```
   base-fiepe   http://localhost:8061   alias padrão da instalação
   corporerm    http://localhost:8051   alias CorporeRM
   ```
   O **alias não se informa** no site nem no conector: é o `DefaultDB` do serviço do RM. Depois de
   conectar, a tela mostra o alias de cada base.

   RM em outro servidor: informe as **bases**, uma por linha, `nome=endereço` (ou só o endereço):
   ```
   homolog=https://rm-homolog.cliente.com.br:8051
   producao=https://rm.cliente.com.br:8051
   ```
3. Baixe os **dois arquivos** para a **mesma pasta**: `conector_rm.py` e o atalho
   `abrir_conector.bat` (já vem com as bases e o endereço do site).
4. Dê **dois cliques no `abrir_conector.bat`**. A janela fica aberta e mostra o **código de
   pareamento** em destaque — ele já vai **copiado**: é só colar (Ctrl+V) no campo da tela.
5. Clique **Conectar**. Se o navegador pedir permissão para acessar a **rede local**, permita.
   Informe usuário e senha do RM (ficam só na memória da aba).

O código de pareamento é gerado uma vez e guardado em `conector_rm_config.json`, ao lado do
conector: **não muda a cada abertura** (para trocar: `--novo-codigo`). Também dá para dar dois
cliques direto no `conector_rm.py`: na primeira vez ele pergunta o endereço do RM e do site e guarda.
Se algo der errado, a janela não fecha sozinha: mostra o erro e espera um Enter.

> Baixou várias vezes e o navegador salvou como `conector_rm (2).py`, `(3)`...? Tudo bem: o
> `abrir_conector.bat` abre sempre o **mais novo** da pasta (a janela mostra qual).
>
> Para testar se o conector está no ar, abra `http://127.0.0.1:8765/ping` no navegador: aparece a
> versão e se o site é aceito. **Não** teste em `localhost:8051` (ou a porta do RM): essa é a porta do
> próprio RM, que não mostra nada na página inicial.
>
> A janela abriu e fechou na hora? É o conector antigo (até 1.1) aberto com dois cliques, sem o
> comando. Baixe o novo e use o `abrir_conector.bat`.
> Conector antigo (1.0): funciona com uma base só e sem "se já existir". A tela avisa; baixe o novo.

</details>

### Eventos contábeis: puxar, juntar e enviar
1. **DataServer**: informe o nome do DataServer de eventos contábeis (o que aparece em
   `/rmsrestdataserver/rest/<NOME>`). Fica lembrado no navegador. O campo chave já vem
   `CODCOLIGADA,CODEVENTO` (no RM a chave vira `1$_$1`).
2. **Puxe**: método **GET**, escolha a base de origem ("de: ..."). Na aba *Parâmetros*, use filtro
   (ex.: `filter=CODCOLIGADA = 1`) e marque **Trazer completo** para vir com os itens de débito e
   crédito (`TITMEVCDB`/`TITMEVCCR`; um GET por evento). Para um só, digite a chave (`1$_$1`).
3. **Usar como corpo** (ou **Anexar ao corpo**). **Anexar arquivos .json** junta eventos de outros
   lugares (envelope do GET, lista, um registro ou vários objetos soltos). Dá para editar o JSON à mão.
4. Coligada diferente no destino? **Trocar para a coligada** muda `CODCOLIGADA` no evento e nos itens
   (e, se marcado, `CODCOLCONTA`), inclusive `id`/`parent_id`.
5. **Envie**: método **POST**, base de destino ("para: ..."). Marque/desmarque os registros na lista.

### Desempenho (conector 2.1)
- **Envio em lote:** a tela manda pacotes de 25 registros, com barra de progresso e botão **Parar**
  (para depois do pacote atual; o que deu certo sai da seleção). Dentro de cada pacote o conector
  envia até **4 ao mesmo tempo** — sem sobrecarregar o RM. "Parar no primeiro erro" envia um por vez.
- **Conexão reaproveitada:** o conector não refaz a conexão (HTTPS) a cada registro — faz diferença
  em VPN.
- **Nova tentativa automática** em falha de rede ou RM ocupado (HTTP 502/503/504) para consultas,
  alterações e exclusões. **Inclusão (POST) nunca é repetida**, para não duplicar registro.
- **HTTP 200 não basta:** se o RM responder 2xx com erro em `messages`, a tela mostra como erro.
- **Trazer completo** (GET com tabelas filhas) busca vários registros ao mesmo tempo.
- Ao fim do lote, a tela mostra sucesso, pulados, erros e o **tempo total**.

### Coligada (filtro)
Campo **Coligada (filtro)** na requisição, em todas as telas que usam a API:
- vai no cabeçalho `CODCOLIGADA` (o contexto que DataServers por coligada exigem) e vale mais que o
  `CODCOLIGADA` da aba Cabeçalhos;
- o resultado do GET fica **só com os registros dessa coligada** (a tela diz quantos ficaram de fora).
  Cadastros sem coligada, como usuários, não são afetados;
- no *Corpo*, se houver registros de outra coligada, a tela oferece **Selecionar só os da coligada X**;
- no envio, cada registro vai com a própria coligada.

Vazio = sem filtro. As bibliotecas de cadastros começam com a coligada 1; a tela lembra o que você usar.
Coligada em que o usuário não tem permissão dá *"Você não está autorizado a utilizar esta
funcionalidade do sistema"*: confira o número.

### Cabeçalhos (aba "Cabeçalhos", conector 2.2)
Como os *Headers* do Postman: um por linha, `nome: valor`. Vão em toda chamada ao RM (o usuário e a
senha o conector põe sozinho; `Authorization`, `Host` e parecidos são recusados).
- **`CODCOLIGADA`**: contexto da coligada. DataServers por coligada (ex.: `EstLOCData`,
  `FisTributoData`, `PatGrupoPatrimonioData`) **dão erro sem ele**, mesmo funcionando no Postman com o
  cabeçalho. As bibliotecas de locais de estoque, tributos e grupos de patrimônio já vêm com
  `CODCOLIGADA: 1`. No envio em massa ele acompanha a coligada de cada registro.
- **`Alias`**: escolhe a base do RM quando o servidor tem mais de uma (ex.: `CorporeRM`).

A tela lembra os cabeçalhos por tela, neste navegador. Conector anterior ao 2.2 não manda
cabeçalhos: a tela avisa para baixar o `conector_rm.py` novo.

### Opções de envio (aba "Opções de envio")
- **Se já existir** (só POST): *pular* (padrão), *alterar* (manda PUT) ou *enviar POST mesmo assim*.
  A tela consulta cada registro pela chave antes.
- **Incluir N registros** manda todos os selecionados de uma vez. Para conferir antes, use o botão
  **Testar com 1** ao lado (manda só o primeiro). O que dá certo sai da seleção: o próximo clique manda
  só o restante.
- **Não enviar campos vazios (null)** vem marcado (num PUT, `null` apaga o valor no RM). `id` e
  `parent_id` do GET não são enviados (o RM monta a chave pelos campos).
- *Ver como o primeiro registro vai ser enviado* mostra o corpo exato da chamada.

O resultado mostra cada registro com a ação (incluído / alterado / pulado), o HTTP e a mensagem do
RM — com a explicação dos códigos conhecidos (ex.: **0007**: registro já existe, código ligado
inexistente na base ou campo obrigatório faltando).

### Erros comuns
| Mensagem | Causa provável | Como corrigir |
|---|---|---|
| "Nenhuma base do RM configurada" | Conector sem base | Adicione a base no quadro de conexão (*Adicionar base do RM*) |
| Base com bolinha vermelha / "O RM não respondeu" | Endereço ou porta errados, VPN desligada, serviço do RM parado | Siga o "como corrigir" mostrado ao lado da base |
| Não encontrei o conector | Janela fechada, porta errada (ex.: a do RM, 8051, no campo "Porta do conector") ou permissão de rede local negada | Abra o conector; use a porta da linha "Porta:" da janela (padrão 8765); permita o acesso |
| Código de pareamento inválido | Código digitado errado, ou `--novo-codigo` usado | Cole de novo (Ctrl+V logo depois de abrir o conector) |
| Porta já está em uso | O conector já está aberto em outra janela | Use a janela que já está aberta, ou feche-a |
| "Aberto para outro endereço de site" / Origem não autorizada | Conector aberto para outro endereço (ex.: o site oficial, e você está num endereço de deploy da Vercel `acelerador-xxxxxxxxx-...vercel.app`) | Baixe de novo os dois arquivos pela tela e abra o atalho novo: a partir do 1.3 ele aceita também os próximos deploys |
| "Aceita este site, mas o navegador barrou" | Permissão de rede local negada no navegador | Ícone à esquerda do endereço → permitir "Rede local"; se não houver a opção, é política da empresa |
| Base desconhecida | A base não foi aberta no conector | Reabra o conector com `--rm nome=endereço` para ela |
| Certificado não confiável | RM com HTTPS autoassinado | Reabra com `--aceitar-certificado-autoassinado` |
| RM recusou a conexão / não encontrei o endereço | Porta errada, serviço parado ou VPN desligada | Confira `--rm`, a VPN e o serviço do RM |
| HTTP 401 / 403 | Senha errada / usuário sem permissão no DataServer | Confira usuário e perfil de acesso no RM |
| Login recusado (`[FE005] Usuário ou Senha inválidos`) com um usuário que existe | Teste feito em **outra base** (confira a base e o endereço na mensagem), usuário de outro ambiente, usuário só com login OIDC ou bloqueado | Escolha a base certa em *Testar na base* (ou *testar login* na linha da base); use um usuário com senha do RM desse ambiente |
| "A resposta passou do limite do conector... chegou cortada" | Consulta grande (ex.: tributos de uma base inteira); até o conector 2.2 o limite era 2 MB | Atualize o conector (2.3 aceita até 50 MB) ou traga menos: **Coligada (filtro)** ou `filter` em Parâmetros |
| "não é um JSON válido" ao subir um arquivo que abre normalmente | Arquivo salvo em UTF-16 (PowerShell `>`/`Out-File`) | A partir desta versão a tela lê UTF-8 e UTF-16; se persistir, abra no Notepad++ e confira se o JSON está completo |
| "Você não está autorizado a utilizar esta funcionalidade do sistema" | Coligada (filtro ou `CODCOLIGADA`) em que o usuário não tem permissão | Confira o número da coligada; se estiver certo, peça a permissão do perfil nela |
| "Conector desatualizado" / "não manda cabeçalhos" | O conector aberto na máquina é anterior ao do site (o site atualiza sozinho; o `conector_rm.py` não) | Baixe pelo botão do aviso, salve na mesma pasta, feche a janela preta do conector antigo e abra de novo |
| Erro no GET de locais de estoque, tributos ou outro DataServer por coligada, que funciona no Postman | Falta o contexto da coligada (o Postman manda o cabeçalho `CODCOLIGADA`) | Aba **Cabeçalhos**: `CODCOLIGADA: 1` (conector 2.2 ou mais) |
| [0007] Column 'NIVELESTOQUE' não permite valores nulls (ou "campo X é obrigatório") | A base de destino exige um campo que o JSON não traz (ou traz null) — comum entre versões do RM | No resultado do envio, informe o valor em **Preencher nos que não têm** e inclua de novo. Para saber o valor, faça um GET de um registro que já existe nessa base |
| [0007] Column 'X' não permite valores nulls, mas o JSON tem o campo (ex.: `"NIVELESTOQUE": "1"`) | O número veio como **texto** (entre aspas) e o RM trata como vazio; nos registros com número (`1`) passa | O *Corpo* avisa campos com texto e número misturados: clique em **Converter para número** |
| [0007] Violação de chave estrangeira (locais de estoque) | Um código ligado não existe no destino. Num local, só a **filial** (`CODFILIAL`) e o **nível** (`NIVELESTOQUE`) ligam a outro cadastro; os outros campos vêm `null` e não são enviados | Cadastre no destino as filiais da coligada antes dos locais; confira o nível usado num local feito pelo RM. Quando o RM repassa o detalhe do banco, a mensagem diz a tabela ligada que falta (ex.: `GFILIAL`); em toda linha com erro, **ver resposta do RM** mostra o retorno completo |
| [0007] Valor inválido para o campo Nível de Estoque (ou outro campo) | O valor que veio no JSON (ou que você preencheu) não existe nas opções desta base | No resultado do envio, **Ver valores desta base** lista o que os registros dela usam; clique num valor e em **Trocar nos selecionados** |
| Dois registros com a mesma chave no envio (ex.: `1$_$1$_$001` duas vezes) | O mesmo registro está duas vezes no corpo (ex.: o mesmo JSON subido duas vezes) | O aviso no *Corpo* tem **Tirar os repetidos** (fica o primeiro de cada chave) |
| [0007] Chave duplicada mesmo com "pular" | O campo chave não é o da tabela (a consulta "já existe?" não acha) ou a duplicidade é num índice único / tabela filha | Deixe o campo chave vazio para usar o descoberto pelo `id`, ou clique em **Usar** no aviso abaixo dele |
| [0007] Falha ao ativar restrições | Já existe, código ligado inexistente na base ou campo obrigatório | Use "se já existir: pular/alterar"; confira contas, fórmulas, coligada |

Segurança: o conector só escuta na própria máquina (`127.0.0.1`), exige o código de pareamento, só
aceita a origem do site, só chama as bases abertas com `--rm` e só em `/rmsrestdataserver/` e
`/api/`. Senha, usuário e conteúdo das chamadas **não** aparecem no log da janela.

> **Use homologação primeiro.** O formato das URLs do REST do RM (chave na URL, filtros) foi
> deduzido de exemplos e deve ser confirmado na primeira chamada em cada cliente.

---

## 6. XML de parâmetros e Parâmetros Gerais

**Tela:** `/parametros-gerais` · Biblioteca de páginas de parâmetros exportadas pelo RM, organizada
por **módulo** e **categoria** (como no menu do RM). Em Compras, Estoque e Faturamento ela se chama
**Parâmetros Gerais** (o nome da tela no RM); nos demais módulos e na visão geral, **XML de
parâmetros**. A base que vem no site tem 279 páginas: Financeiro 135, Fiscal 77, Compras, Estoque
e Faturamento 30, Patrimônio 21, Contábil 16. Os arquivos
que os analistas enviam entram junto.

1. **Encontrar:** escolha o módulo e a categoria nos botões (ex.: Financeiro › Contas a pagar) e/ou
   pesquise pelo nome (sem acento, palavras em qualquer ordem; acha também na descrição e no código).
2. **Nome amigável:** cada página aparece com um nome legível (ex.: *Definições gerais*); o nome do
   arquivo original fica ao lado. Quando o mesmo arquivo serve a várias páginas, a tela avisa.
3. **Ver parâmetros:** mostra o arquivo página por página do assistente do RM, com nome, tipo
   (sim/não, número, data, texto) e valor de cada parâmetro. A página que corresponde ao nome
   escolhido vem primeiro e destacada. O filtro acha uma página, um parâmetro ou um valor.
4. **Descrever:** corrija o nome, a categoria e os módulos, e escreva para que serve a página.
   Vale para todo o time; apagar um campo volta ao valor original.
5. **Enviar:** arraste um ou vários XMLs (até 5 MB cada) e informe o módulo e a categoria (se não
   informar, o módulo sai do código do arquivo: 01 Contábil, 02 Financeiro, 03 Fiscal, 04
   Compras, Estoque e Faturamento, 05 Patrimônio). O arquivo é validado e guardado **exatamente como
   veio**; o mesmo arquivo enviado de novo não duplica.
6. **Baixar:** *Baixar* em cada linha (o arquivo sai com o nome amigável), ou marque vários e use
   **Baixar marcados** (`.zip`). Os marcados continuam valendo quando você muda a pesquisa.
7. **Excluir:** só para arquivos enviados (a base do site não se exclui). Reversível e registrada.

Os interpretadores MIT 041 (seção 8) apontam, para cada seção da MIT, as páginas de parâmetros
relacionadas: o link abre esta tela já filtrada.

> A base do site fica em `data/parametros_base/` (`catalogo.json` + `arquivos/`). Para mudá-la, veja
> [Desenvolvimento](DESENVOLVIMENTO.md). Arquivos de cliente: prefira enviar pela tela.

---

## 7. Cadastro de Fórmulas

**Tela:** `/cadastro-formulas` · Biblioteca de fórmulas do RM no formato **Fórmulas TOTVS**
(`.TotvsFormula`), o mesmo da exportação/importação de fórmulas do RM.

**O formato:** o `.TotvsFormula` é um arquivo compactado (gzip) com um XML de exportação do RM
(`ArrayOfRMSImpExpDataItem`), um item por fórmula. Cada item traz a linha da `GFORMULA` (coligada,
aplicação, **código**, **título**, texto...), as fórmulas que ela usa (*dependências*) e um código de
conferência (`Crc`). A ferramenta guarda cada item **sem alterar nada** e o devolve igual: por isso o
arquivo baixado é importado pelo RM.

1. **Enviar:** no RM, exporte as fórmulas pelo cadastro de Fórmulas (uma ou várias num arquivo).
   Escolha o **módulo** (opcional; sem ele, vale o sistema da fórmula) e arraste um ou vários
   `.TotvsFormula` (até 4 MB cada). Cada fórmula do arquivo entra na biblioteca classificada por
   **código, título, sistema e módulo**. A mesma fórmula (mesmo código, título, texto e
   dependências) enviada de novo — mesmo de outra exportação — **não duplica**; se o texto mudou, entra
   como outra versão e a lista mostra "N versões".
2. **Encontrar:** pesquise por código (ex.: `BC.009`) ou título (ex.: `base ipi`), sem acento.
   Marque *procurar também no texto da fórmula* para achar pelo conteúdo (ex.: `TABITEM`). Os botões
   de sistema filtram por aplicação e os de módulo, pelo módulo (Patrimônio, Fiscal...).
   **Descrever** permite escrever para que serve a fórmula e ajustar os módulos (vale para o time).
3. **Entender:** **Ver fórmula** mostra o sistema, o texto completo, as fórmulas que ela usa e de
   qual arquivo/data veio.
4. **Baixar:** *Baixar* em cada fórmula (arquivo `CODIGO.TotvsFormula`) ou marque várias e use
   **Baixar marcadas** (um `.TotvsFormula` só, com todas). As dependências vão junto. No RM, importe
   pelo processo de importação do cadastro de Fórmulas.
5. **Excluir:** reversível e registrada, como no Dicionário de XMLs.

| Aplicação | Sistema |
|---|---|
| T | Gestão de Estoque, Compras e Faturamento (módulo Compras, Estoque e Faturamento) |
| D | Gestão Fiscal |
| F | Gestão Financeira |
| C | Gestão Contábil |
| I | Gestão Patrimonial |
| G, P, V, A | Globais, Folha, RH, Ponto (letras ainda não vistas em arquivo real) |

Outras letras aparecem como "Aplicação X".

---

## 8. Interpretadores MIT 041 por módulo

**Telas:** `/interpretador-mit041/patrimonio`, `/fiscal`, `/financeiro`, `/contabil` (também pelo
card do módulo na página inicial). São **quatro interpretadores independentes**: cada um foi
montado a partir da MIT 041 de referência do módulo e só procura o que faz sentido nele. Não há
interpretador genérico. Compras, Estoque e Faturamento continuam no Hub MIT 41 (seção 1).

**Como usar:** antes de enviar, a tela mostra o que o interpretador procura (seções esperadas e o
que ele confere). Envie o **PDF** da MIT (até 15 MB) ou cole o **texto**. O documento é lido e
descartado: só a contagem de pontos vai para o log de uso.

**O que sai:**
- **Resumo:** seções encontradas, obrigatórias ausentes, erros, atenções, informações, itens de escopo.
- **Pontos de atenção**, do mais grave ao mais leve, cada um com o trecho da MIT (e a página) que o
  justifica. **Copiar pontos** leva a lista para um e-mail ou para a revisão com o cliente.
- **Seções:** a lista do que a MIT deveria ter, com o que foi achado e links para os XMLs de
  parâmetros relacionados (a tela abre já filtrada pelo módulo e pelo assunto).
- **Dados extraídos** do módulo e a **tabela de escopo** (itens, P/E, S/N).

**Conferências comuns a todos:** MIT de outro produto (ex.: MIT de Compras enviada no Fiscal),
Dados Gerais vazios, sumário que não bate com o corpo, numeração que pula ou volta, sobras de
modelo (`xxx`, "Erro! Indicador não definido"), seções copiadas de outra, e a tabela de escopo
(item sem marcação P/E ou S/N, item repetido, numeração com buracos).

| Módulo | O que ele lê e confere |
|---|---|
| **Patrimônio** | Máscara do bem (a máscara desenhada x "N dígitos" escrito), lote contábil, cota, cenários de depreciação, moeda, código de barras, aquisição, grupos de bens e operações. Aponta máscara divergente, falta de lote/cota/taxas, integração contábil e evento de depreciação; informa a integração com Compras |
| **Fiscal** | Filiais, regime de PIS/COFINS, tabela de tributos (alíquotas), CFOPs, movimentos de entrada/saída, apurações e obrigações acessórias. Aponta regime x alíquota incoerente (ex.: não cumulativo com 0,65%), tributo apurado sem cadastro, ICMS/IPI sem apuração, retenções sem EFD-Reinf, **DIRF** (extinta), DCTF sem DCTFWeb, ICMS sem EFD ICMS/IPI e o limite de R$ 10,00 de retenção |
| **Financeiro** | Bancos (código conferido com a lista FEBRABAN), meios de pagamento, tipos de documento, classificação financeira (analítica/sintética), parâmetros de clientes/fornecedores, natureza orçamentária (máscara e hierarquia) e CNAB. Aponta conta sintética que aceita lançamento, folha que não aceita, natureza fora da máscara, layout CNAB com mais de um banco e nomes repetidos no escopo |
| **Contábil** | Período contábil (mais de um ativo = erro), máscara e grupos do plano de contas, máscara de centro de custo x níveis citados, históricos, lote, **tipos de movimento x eventos** (contabiliza SIM sem evento, NÃO com evento, estorno sem par), detalhe dos eventos (débito/crédito) e eventos usados mas não detalhados |

Os interpretadores são regras, não IA: um ponto pode ser falso positivo (a MIT explica a exceção em
outro lugar) e algo errado pode passar. Use-os como uma revisão a mais, não como aprovação.

---

## 9. Cadastros em JSON

Bibliotecas de cadastros no formato JSON do RM, com envio em massa para outra base:

| Biblioteca | Módulo | Tela | DataServer | Campo chave |
|---|---|---|---|---|
| **Séries** (`TSERIE`) | Compras, Estoque e Faturamento | `/cadastro-series` | a informar | `id` do GET |
| **Locais de estoque** (`TLOC`) | Compras, Estoque e Faturamento | `/cadastro-locais-estoque` | `EstLOCData` | `CODCOLIGADA,CODFILIAL,CODLOC` |
| **Tipos de documento** (`FTDO`) | Financeiro | `/cadastro-tipos-documento` | `FinTDOData` (sugestão) | `CODCOLIGADA,CODTDO` |
| **Tributos** | Fiscal | `/cadastro-tributos` | `FisTributoData` | `id` do GET |
| **Grupos de patrimônio** | Patrimônio | `/cadastro-grupos-patrimonio` | `PatGrupoPatrimonioData` | `id` do GET |

"`id` do GET" quer dizer que a chave da tabela não foi conferida: para saber se o registro já
existe, o envio usa o `id` que o próprio GET do RM devolve (ex.: `1$_$ICMS`). Se você souber os
campos da chave, informe em *Campo chave*; a tela lembra neste navegador. Os locais de estoque
aparecem como `filial/local` (ex.: `1/01.001`), porque o mesmo código pode existir em várias filiais.

Todas as telas funcionam igual, em três passos:

1. **Subir**: arraste um ou **vários** `.json` de uma vez (ou cole o JSON); escolher ou arrastar de
   novo **soma** à lista (o × tira um arquivo). Arquivos em UTF-8 ou UTF-16 são lidos. Vale o que o GET do
   DataServer devolve (envelope com `data`), uma lista ou um registro só; arquivo grande vai em
   partes. Escolha antes a **classificação** dos registros enviados (ex.: *Estadual*, *ICMS*;
   *Almoxarifado*; *Veículos*), sugerida ou digitada. Antes de guardar saem os campos de auditoria
   (`RECCREATEDBY`, `RECMODIFIEDON`...) e qualquer texto com `@` (e-mail). O mesmo registro enviado
   de novo não duplica.
   **Direto do RM:** no passo 3, faça o GET na base de origem e clique em **Guardar na biblioteca**
   no resultado: os registros entram com a classificação escolhida no passo 1, sem baixar e subir.
2. **Encontrar e escolher**: pesquise por código, nome, descrição ou classificação, filtre pela
   **coligada** e pelas etiquetas de classificação e marque os que precisa. **Classificar** muda as etiquetas e a descrição
   de um registro; **Ver JSON** mostra o que vai ser enviado; **Baixar JSON** baixa os marcados.
3. **Enviar ao RM em massa**: **Levar para o envio** põe os marcados no *Corpo* do Postman
   facilitado (o mesmo da seção 5). Antes de enviar, deixe o JSON no ponto da base de destino:
   - **Ajustar os registros antes do envio**:
     - **tirar campos** de todos os registros (clique nos nomes; sai também das tabelas filhas);
     - **pôr o mesmo valor** num campo (ex.: `CODFILIAL` = 2), em todos ou só nos selecionados;
     - **selecionar só os que atendem** a um filtro (ex.: `CODCOLIGADA` é igual a 1) e tirar do corpo
       os não selecionados;
     - **tirar repetidos** (comum ao juntar vários arquivos do mesmo GET);
   - **Trocar para a coligada** ajusta a coligada em todo o registro.

   Escolha a base de destino e envie: é **um POST por registro**, com o resultado de cada um. O que
   já existir é pulado (ou alterado, em *Opções de envio*).

O *Ajustar os registros* e o anexo de vários `.json` (escolhidos ou arrastados para o *Corpo*)
valem em **todas** as telas que usam o Postman facilitado: Evento Contábil Automático, envio da
GUSUARIO e as bibliotecas desta seção.

**Confira o DataServer de séries e tipos de documento.** Esses dois nomes ainda não foram validados
num RM real: para séries o campo vem vazio. Os de tributos, locais de estoque e grupos de patrimônio
foram informados pelo time.

---

## 10. Dúvidas frequentes

**A ferramenta usa IA?** Não. São regras; cada conclusão mostra a evidência.

**O que fica guardado das fórmulas e parâmetros?** O que você enviar fica na biblioteca, visível para todo o time: o arquivo de parâmetros inteiro e, de cada fórmula, o item exportado pelo RM (inclui o usuário e o CNPJ gravados pelo RM na exportação). Das séries e tipos de documento fica o JSON de cada registro, sem os campos de auditoria e sem e-mails. Não envie o que não puder ser compartilhado com o time.

**Meus dados ficam salvos?** O site guarda apenas: log de uso (ferramenta, ação, contagens, termos
pesquisados e nomes de arquivo — sem conteúdo de MIT, de planilha ou senha); o que você envia para
as bibliotecas (XMLs de tipo de movimento, XML de parâmetros e fórmulas), que fica para todo o
time; os nomes e descrições cadastrados em *Descrever*; e a configuração de clientes (códigos de
acesso). MITs (Hub e interpretadores), planilhas e lotes são processados e descartados. Senha do
RM nunca passa pelo site.

**Achei um resultado errado.** Anote o caso (trecho da MIT, XML, linha do arquivo) e passe para o
time técnico: cada regra é ajustável e cada correção vira um teste automatizado.
