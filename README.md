# Acelerador RM — Ferramentas de implantação TOTVS RM

Conjunto de ferramentas internas para analistas de implantação do TOTVS RM (BackOffice:
Patrimônio, Fiscal, Financeiro, Contábil e Compras, Estoque e Faturamento). Elas aceleram tarefas manuais, repetitivas e sujeitas a erro
humano: ler a MIT 41, achar e limpar XMLs de parametrização, validar arquivos de banco e carregar
cadastros no RM.

**No ar em:** `https://acelerador-rm.vercel.app`

---

## Princípios (valem para tudo no projeto)

1. **Sem IA em produção.** Toda lógica é regra determinística, testável e explicável: cada
   conclusão mostra o porquê (o trecho da MIT, o parâmetro do XML, a linha e a posição do CNAB).
   Onde a regra não tem certeza, a ferramenta diz isso em vez de chutar.
2. **Sem chaves nem tokens de terceiros.** O site não depende de serviço pago nem de API externa.
3. **O site não se conecta ao RM do cliente e não guarda credenciais.** As chamadas ao RM saem da
   máquina do analista, pelo **conector local**; a senha é digitada na hora e nunca é gravada.
4. **Tudo é validado de novo no servidor.** Planilha protegida, lista suspensa ou validação na
   tela ajudam, mas não são garantia.

---

## As ferramentas

A página inicial é organizada **por módulo** (`/modulos/<modulo>`): cada módulo mostra as
ferramentas dele e as bibliotecas (parâmetros, fórmulas, XMLs) já filtradas. As ferramentas que
servem a todos os módulos ficam em "Para todos os módulos".

São cinco módulos: Patrimônio, Fiscal, Financeiro, Contábil e **Compras, Estoque e Faturamento**
(um módulo só, como no RM: um produto, parâmetros 04.xx, fórmulas da aplicação T e todos os
tipos de movimento). A biblioteca de XMLs de parâmetros se chama **Parâmetros Gerais** só em
Compras, Estoque e Faturamento (é o nome da tela no RM); nos demais módulos e na visão geral ela
se chama **XML de parâmetros**.

| Módulo | Ferramentas próprias |
|---|---|
| Patrimônio, Fiscal, Financeiro, Contábil | **Interpretador MIT 041 do módulo** (`/interpretador-mit041/<modulo>`), um por módulo, cada um com a sua MIT de referência e as suas regras |
| Financeiro | + Validador de CNAB |
| Contábil | + Evento Contábil Automático |
| Compras, Estoque e Faturamento | Hub MIT 41 e Dicionário de XMLs (tipos de movimento) |

| # | Tela | Para quê | Guia |
|---|---|---|---|
| 01 | **Hub MIT 41** (`/hub-mit41`) | Lê a MIT 041 uma vez: subprocessos (AS IS / TO BE / GAP) e cruzamento com a biblioteca de XMLs (pronto, ajustar, ficha do que criar) | [guia](docs/GUIA_DO_ANALISTA.md#1-hub-mit-41) |
| 02 | **Dicionário de XMLs** (`/buscador-xml`) | Acha XML de tipo de movimento por nome amigável, código ou descrição, filtra por módulo, mostra a **regra de negócio** e baixa higienizado | [guia](docs/GUIA_DO_ANALISTA.md#2-dicionário-de-xmls) |
| 03 | **Validador de CNAB** (`/validador-cnab`) | Valida CNAB 240/400 e registro online (BB e Caixa), apontando linha, posição e onde corrigir | [guia](docs/GUIA_DO_ANALISTA.md#3-validador-de-cnab-e-registro-online) |
| 04 | **Cadastro da GUSUARIO** (`/gerador-dataserver`) | Planilha-modelo para o cliente, validação em lote, JSON no formato do GET e envio ao RM com um clique | [guia](docs/GUIA_DO_ANALISTA.md#4-cadastro-da-gusuario) |
| 05 | **Evento Contábil Automático** (`/evento-contabil-automatico`) | Postman facilitado: puxa eventos contábeis de uma base, junta arquivos JSON e envia para outra | [guia](docs/GUIA_DO_ANALISTA.md#5-evento-contábil-automático-e-o-conector) |
| 06 | **XML de parâmetros** / **Parâmetros Gerais** (`/parametros-gerais`) | Biblioteca de XMLs de parâmetros do RM por **módulo e categoria** (279 páginas na base): nome amigável, descrição editável, página por página com os valores, envio de vários arquivos e download de um ou vários (.zip) | [guia](docs/GUIA_DO_ANALISTA.md#6-xml-de-parâmetros-e-parâmetros-gerais) |
| 07 | **Cadastro de Fórmulas** (`/cadastro-formulas`) | Biblioteca de fórmulas do RM (`.TotvsFormula`) por **módulo**: código, título, descrição, texto e download de uma ou várias num arquivo que o RM importa | [guia](docs/GUIA_DO_ANALISTA.md#7-cadastro-de-fórmulas) |
| 08 | **Interpretadores MIT 041** (`/interpretador-mit041/patrimonio`, `fiscal`, `financeiro`, `contabil`) | Lê a MIT 041 do módulo (PDF ou texto): seções esperadas, dados extraídos (máscaras, tributos, bancos, períodos, eventos...), escopo e **pontos de atenção** com o trecho que os justifica | [guia](docs/GUIA_DO_ANALISTA.md#8-interpretadores-mit-041-por-módulo) |
| 09 | **Cadastros em JSON**: Séries e Locais de estoque (`/cadastro-series`, `/cadastro-locais-estoque`), Tipos de documento (`/cadastro-tipos-documento`), Tributos (`/cadastro-tributos`), Grupos de patrimônio (`/cadastro-grupos-patrimonio`) | Bibliotecas de cadastros em JSON por módulo: puxar do RM (GET) ou subir vários JSON, classificar, ajustar o JSON para a base de destino e enviar em massa (um POST por registro) | [guia](docs/GUIA_DO_ANALISTA.md#9-cadastros-em-json) |
| — | **Planilha-modelo** (`/planilha-modelo`) | Página pública para o **cliente** baixar a planilha de cadastro | [guia](docs/PLANILHA_MODELO.md) |

Fluxo típico de uma implantação de Compras, Estoque e Faturamento:

```
MIT 41 (PDF) ──► Hub MIT 41 ──► fichas: pronto / ajustar / criar
                                         │
                                         ▼
                      Dicionário de XMLs (regra de negócio + XML higienizado)
                                         │
                                         ▼
                              parametrização no RM

Cadastros: planilha-modelo ──► cliente preenche ──► Cadastro da GUSUARIO (valida)
                                                       │
                                                       ▼
                                     conector (na máquina do analista) ──► RM

Eventos contábeis: base de origem ──GET──► Evento Contábil Automático ──POST──► base de destino
                                         ▲ (+ arquivos .json)
```

Fluxo de Patrimônio, Fiscal, Financeiro e Contábil:

```
MIT 041 do módulo (PDF) ──► Interpretador do módulo ──► pontos de atenção (com o trecho)
                                    │                     + dados extraídos + escopo
                                    ▼
                XML de parâmetros / Fórmulas do módulo (links por seção da MIT)
```

---

## Arquitetura em uma tabela

| Peça | Escolha |
|---|---|
| Frontend | Next.js 15 (App Router) + Tailwind, em `app/` |
| Backend | FastAPI (Python), empacotado como **uma única função** serverless na Vercel (`api/index.py`) |
| Banco | Neon (Postgres serverless); SQLite automático em desenvolvimento |
| Hospedagem | Vercel |
| Conector RM | Script Python (só biblioteca padrão) que roda na máquina do analista: `public/conector/conector_rm.py`. Serve o Acelerador em `http://127.0.0.1:8765` e fala com as bases do RM |

Detalhes, rotas, banco e modelo de segurança: [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

> **Atenção:** como o backend é uma função só, **um erro de import em qualquer arquivo derruba a
> API inteira**. Por isso existe o `scripts/smoke_test.py`, que roda antes de todo commit.

---

## Rodando local

```powershell
# Backend (na raiz do projeto)
.venv\Scripts\activate
uvicorn api.index:app --host 127.0.0.1 --port 8000   # sem --reload (trava nesta configuração)

# Frontend (outro terminal, com o backend rodando)
npm run dev
```

- Site: `http://localhost:3000`. Em desenvolvimento, `/api/*` é redirecionado para o uvicorn
  (ver `next.config.mjs`).
- API sozinha: `http://localhost:8000/docs`.
- Sem `DATABASE_URL`, o backend usa um SQLite local (`dev.db`).

Testes e regras de trabalho: [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md).

```powershell
python -m pytest -q tests          # testes automatizados
python scripts/smoke_test.py       # obrigatório antes de cada commit
```

---

## Documentação

| Documento | Para quem | Conteúdo |
|---|---|---|
| [docs/GUIA_DO_ANALISTA.md](docs/GUIA_DO_ANALISTA.md) | Analistas | Passo a passo de cada tela, limites e dicas |
| [docs/ARQUITETURA.md](docs/ARQUITETURA.md) | Desenvolvimento | Peças, rotas da API, banco, segurança, fluxos de dados |
| [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md) | Desenvolvimento | Ambiente, testes, regras de commit e como estender cada ferramenta |
| [docs/HISTORICO_E_DECISOES.md](docs/HISTORICO_E_DECISOES.md) | Time e coordenação | O que foi feito em cada frente, decisões tomadas e o que ainda falta validar |
| [docs/CONFIGURACAO_CONSOLES.md](docs/CONFIGURACAO_CONSOLES.md) | Quem administra | Vercel, Neon, variáveis de ambiente, cadastro de clientes |
| [docs/PLANILHA_MODELO.md](docs/PLANILHA_MODELO.md) | Analistas | Planilha de cadastro de usuários (GlbUsuarioData) |

---

## O que o projeto **não** faz (por decisão)

- **Não gera arquivo de remessa CNAB.** Só valida e corrige valores fixos; o RM já gera a remessa.
- **Não usa IA** em nenhuma ferramenta (ver Princípios).
- **O servidor não chama o RM do cliente.** Quem chama é o conector, na máquina do analista.
- **Não guarda senha** do RM em lugar nenhum (nem no navegador, nem no conector, nem no banco).
