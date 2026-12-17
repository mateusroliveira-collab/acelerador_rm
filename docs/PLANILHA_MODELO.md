# Planilha-modelo: Cadastro de Usuário (GlbUsuarioData)

O **modelo Excel (.xlsx) é gerado pelo próprio site** a partir dos campos do sistema, então nunca fica
diferente do que o validador espera. Não depende de Google nem de link.

- **Baixar o modelo** (analista): Cadastro da GUSUARIO > **Em lote (planilha)** > *Baixar modelo Excel (.xlsx)*.
  Com o campo **Cliente** preenchido, a aba "Listas" já vem com os códigos de acesso dele.
- **Página para o cliente:** `/planilha-modelo` (o analista copia o endereço pelo botão
  *Copiar link para o cliente*). Lá o cliente baixa o Excel ou o CSV; se houver uma planilha do Google
  configurada (`PLANILHA_MODELO_GLB_USUARIO`), aparece também *Criar cópia no Google Sheets* (opcional).
- **Validar:** na aba **Em lote**, *Enviar planilha preenchida (.xlsx ou CSV)* (ou colar as linhas).
  Erros voltam por linha e, para `.xlsx`, também a **planilha marcada** (células em vermelho + comentário).
- **Teste com dados fictícios:** `python scripts/gerar_planilha_teste.py` (ou use
  `docs/exemplos/cadastro_usuarios_ficticio.xlsx`): 30 usuários, 27 válidos e 3 com erro (linhas 6, 12 e 20).

Abaixo, a especificação do conteúdo do modelo (a mesma vale para uma planilha do Google, se preferir
montar uma à mão). Desde a versão 3 o modelo é **enxuto**: só o que o cliente costuma saber (na
versão 4 entrou a coluna `SENHA`, a senha inicial), com os nomes técnicos do `GlbUsuarioData` e valores como o RM grava (1/0, T/F). A lista de
colunas fica em `campos_planilha` (`api/_lib/dataserver/glb_usuario/modulo.py`).

Os demais campos vão com o padrão: `ACESSONET` = T, `IGNORARAUTENTICACAOLDAP` = F,
`OIDC_ENABLED` = 0 e, na inclusão, `NUMLOGININVALIDO` = 0. Se um cliente precisar de algum deles
(ex.: `CODUSUARIOREDE`/`DOMINIOREDE` para login de rede), basta **acrescentar a coluna** com o nome
técnico (tabela "Outros campos aceitos"): a leitura reconhece qualquer campo do schema. Os outros
segredos (`TOTPSECRETKEY`, senhas de redes sociais...) e os campos controlados pelo RM nunca entram.

## Aba "Dados"
Linha 1 = cabeçalho (congelada e protegida). Linhas 2 a 501 = dados (até 500 usuários).

| Col | Cabeçalho | Obrig. | Validação / formato |
|---|---|---|---|
| A | `CODUSUARIO` | Sim | texto (login; chave do registro; sem espaços) |
| B | `NOME` | | texto |
| C | `CODACESSO` | Sim | lista = `Listas!A2:A200` (recusa valor fora da lista) |
| D | `DATAINICIO` | Sim | data, formato `dd/MM/yyyy` |
| E | `EMAIL` | | e-mail válido |
| F | `STATUS` | | lista `1`, `0` (vazio = 1, ativo) |
| G | `OBRIGAALTERARSENHA` | | lista `T`, `F` (vazio = T; `1`/`0` também aceitos) |
| H | `DATAEXPIRACAO` | | data, formato `dd/MM/yyyy` (vazio = sempre válido; não antes de `DATAINICIO`) |
| I | `ULTIMACOLIGADA` | | inteiro (vazio = 1 na inclusão) |
| J | `SENHA` | | senha inicial, **só na inclusão**: mínimo 8 caracteres, maiúscula, minúscula, número e caractere especial, sem espaços (validação na própria planilha e no site). Vazia = a *Senha inicial* da tela de envio. Numa alteração é ignorada |

Outros campos aceitos como coluna a mais (fora do modelo):

| Cabeçalho | Validação / formato |
|---|---|
| `NOMESOCIAL`, `CODEXTERNO`, `LIVEID`, `USERID`, `USERIDFLUIGIDENTITY`, `USUARIOTWITTER`, `USUARIOFACEBOOK`, `USUARIOLINKEDIN` | texto |
| `CODUSUARIOREDE`, `DOMINIOREDE` | texto (preencha os dois juntos) |
| `IGNORARAUTENTICACAOLDAP` | `T`, `F` (vazio = F) |
| `ACESSONET` | `T`, `F` (vazio = T) |
| `OIDC_ENABLED` | `1`, `0` (vazio = 0) |
| `DIASEXPSENHA` | inteiro, 0 ou maior |
| `INTEGRADOFLUIG`, `CONFIRMABTNOK`, `FULLDETERMINED` | inteiro *(tipo inferido nos dois últimos)* |

Formatação:
- Cabeçalho em negrito, centralizado, com **filtro**. Obrigatórios com fundo amarelo (`#FFF2CC`); demais brancos.
- Colunas de texto com formato **Texto simples** (preserva zeros à esquerda); datas em `dd/MM/yyyy`.
- Em cada título, uma **nota** com o nome do campo na tela do RM, o formato e como preencher.
- Validações rígidas ("Rejeitar entrada") com seta de lista onde houver.
- Linha 1 congelada e protegida.

> Não renomeie os títulos: o reconhecimento depende deles (há um teste automatizado que garante o
> mapeamento). Planilhas antigas, com os rótulos da tela (`Usuário *`, `Ativo`...) e `Sim`/`Não`,
> continuam sendo aceitas.

## Aba "Listas"
| A |
|---|
| `Códigos de acesso` *(título)* |
| `Acesso01` |
| `Acesso02` |
| *(o analista substitui pelos códigos do cliente; até a linha 200)* |

Protegida (só o analista edita). Se ficar com os valores de exemplo, o cliente só conseguirá escolher
`Acesso01`/`Acesso02`: **lembre de preencher antes de compartilhar a cópia.**

## Aba "Instruções"
Texto para o cliente (protegida):

1. Preencha a aba **Dados**, uma linha por usuário. Colunas com fundo amarelo são obrigatórias.
2. O cabeçalho usa os nomes dos campos do RM (ex.: `CODUSUARIO`).
3. Passe o mouse no título da coluna para ver o que é e como preencher.
4. Sim/não como o RM grava: `STATUS` `1`/`0`; `OBRIGAALTERARSENHA` `T`/`F` (o texto sai das colunas do modelo).
5. Colunas com seta têm uma lista: escolha o valor. Datas: DD/MM/AAAA.
6. `SENHA`: senha inicial do usuário novo (regra acima); ele troca no primeiro acesso se `OBRIGAALTERARSENHA` = T. Envie a planilha só ao analista, por canal seguro.
7. Não altere o cabeçalho nem a ordem das colunas.
8. Ao terminar, avise o analista.

Abaixo do texto, a aba traz o **dicionário dos campos** (campo, descrição, obrigatório, formato).

Exemplo de linha (colunas A a I):
`maria.silva | Maria Silva | Acesso01 | 01/12/2026 | maria.silva@exemplo.com | 1 | T | | 1`

## Saída
- **JSON (formato do GET)**: `{"messages": [], "length": N, "data": [ ... ]}`, cada registro com as
  39 chaves do GET na mesma ordem (`id` = `CODUSUARIO`; o que não foi preenchido sai `null`).
- **Envio ao RM** (conector / JSONL): um registro por chamada, só com os campos preenchidos.

## Como usar
### Com o modelo Excel (recomendado)
1. Cadastro da GUSUARIO > **Em lote (planilha)**: preencha **Cliente** (para vir com os códigos de
   acesso dele) e, no passo 1, clique **Baixar modelo Excel (.xlsx)**. Sem cliente cadastrado, troque os códigos de exemplo da
   aba **Listas** antes de enviar (Revisão > Desproteger planilha, sem senha).
2. Envie o arquivo ao cliente (ou o link `/planilha-modelo`, botão *Copiar link*).
3. Quando o cliente devolver: no passo 2, arraste a planilha para a área indicada e clique **Validar**.
4. Erros: **Baixar planilha marcada** (células em vermelho com comentário + aba "Erros"), devolva ao
   cliente, repita.
5. Tudo válido: no passo 3, **Enviar ao RM** pelo conector (Testar login, depois o teste com um
   registro; para incluir, informe a *Senha inicial para usuários novos*) ou baixe o JSONL e use o
   script exibido na tela.

### Com uma planilha do Google Sheets (opcional)
1. Botão **Abrir planilha modelo** (aparece se `PLANILHA_MODELO_GLB_USUARIO` estiver configurada) →
   *Fazer uma cópia*, preencha a aba **Listas** e compartilhe a cópia com o cliente como **Editor**.
2. Quando o cliente terminar: aba **Dados**, `Ctrl+A`, `Ctrl+C`; na ferramenta, aba **Em lote**,
   cole e clique **Validar lote**. Daí em diante, igual aos passos 4 e 5 acima.

## Limites
- A proteção e a validação do Google **não são segurança** (o cliente pode colar valores por cima, e o
  dono de uma cópia pode alterar tudo). A ferramenta valida tudo de novo ao receber.
- Até 500 linhas por lote.
- O modelo não leva senha nem dado de ninguém; só o cliente digita dados na **cópia dele**. A cópia
  preenchida tem as **senhas iniciais**: trate como confidencial (canal seguro, apague depois da
  carga). O site lê a planilha em memória e não guarda nada dela; o log leva só contagens.
