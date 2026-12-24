"""
Modelos de dados (tabelas) do banco.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, UniqueConstraint
from sqlalchemy.sql import false as sa_false, true as sa_true

from .db import Base


class RegistroUso(Base):
    """
    Um registro por ação relevante em qualquer uma das ferramentas --
    pra ter visibilidade de uso real (o que é mais usado, com que
    frequência, taxa de sucesso), sem guardar dado sensível do
    conteúdo em si (nunca salva XML/CNAB/MIT41 inteiro, só metadados).
    """

    __tablename__ = "registro_uso"

    id = Column(Integer, primary_key=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    ferramenta = Column(String(50), index=True)  # "xml", "cnab", "mit41", "registro_online"
    acao = Column(String(100))  # "buscar", "validar-240", "sugerir-grupo", etc.
    detalhes = Column(Text, nullable=True)  # contexto livre, em JSON (string)
    sucesso = Column(Boolean, default=True)


class XmlPersonalizado(Base):
    """
    Um XML enviado pelo próprio usuário pra usar como referência, fora
    da base padrão (data/xml_base/, que só muda via commit no Git).

    Guarda o conteúdo ORIGINAL e o já HIGIENIZADO (calculado uma vez, no
    momento do envio) -- assim o download fica instantâneo depois, sem
    reprocessar. Isso é o "banco de XMLs" de verdade nesse projeto: como
    a Vercel não tem sistema de arquivos persistente, aqui é onde um XML
    enviado pelo usuário sobrevive de fato entre deploys.
    """

    __tablename__ = "xml_personalizado"

    id = Column(Integer, primary_key=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    grupo = Column(String(10), index=True)
    nome_arquivo = Column(String(255))
    conteudo_original = Column(Text)
    conteudo_limpo = Column(Text)
    campos_zerados = Column(Integer, default=0)
    # Exclusão reversível: a linha nunca é apagada, só marcada e escondida das buscas.
    excluido = Column(Boolean, default=False, nullable=False, server_default=sa_false())
    excluido_em = Column(DateTime, nullable=True)


class GrupoXml(Base):
    """
    Grupo de movimento do Dicionário de XMLs criado pelos analistas (ex.: 5.2), quando um
    XML enviado tem um código cujo grupo não está entre os fixos de config.GRUPOS. Os fixos
    continuam no código (têm pasta em data/xml_base/); estes só existem no banco.
    """

    __tablename__ = "grupo_xml"

    codigo = Column(String(10), primary_key=True)
    label = Column(String(120))
    descricao = Column(Text, nullable=True)
    criado_em = Column(DateTime, default=datetime.utcnow)


class FormulaTotvs(Base):
    """
    Uma fórmula do RM (GFORMULA) vinda de um arquivo .TotvsFormula enviado por um analista.

    `item_xml` é o <RMSImpExpDataItem> original, sem nenhuma alteração além da imagem
    <preview> (igual em todos os itens), trocada por uma marca e guardada uma vez só em
    ImpExpPreview. Na hora de baixar, a imagem volta e o item fica byte a byte igual ao
    exportado -- o Crc do item continua válido e o RM importa.
    Código, título, sistema e texto ficam em colunas para listar e pesquisar sem abrir o XML.
    """

    __tablename__ = "formula_totvs"

    id = Column(Integer, primary_key=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    codcoligada = Column(Integer, nullable=True)
    aplicacao = Column(String(5), index=True)
    codigo = Column(String(64), index=True)
    titulo = Column(String(255))
    texto = Column(Text)
    dependencias = Column(Text, nullable=True)  # códigos separados por vírgula
    item_xml = Column(Text)
    hash = Column(String(64), index=True)  # mesma fórmula (código, título, texto...) já guardada = não duplica
    arquivo_origem = Column(String(255))
    # Cadastro do analista: título descritivo (o TITULO do RM fica como veio) e módulos
    # (vazio = os da aplicação, ex.: F -> financeiro; ver modulos.py).
    descricao = Column(Text, nullable=True)
    modulos = Column(String(120), nullable=True)
    excluido = Column(Boolean, default=False, nullable=False, server_default=sa_false())
    excluido_em = Column(DateTime, nullable=True)


class ImpExpPreview(Base):
    """Imagem <preview> dos itens de exportação do RM (a mesma em todos): guardada uma vez."""

    __tablename__ = "impexp_preview"

    hash = Column(String(40), primary_key=True)  # sha1 do conteúdo
    conteudo = Column(Text)


class ParametroPersonalizado(Base):
    """
    Um XML de parâmetros gerais enviado por um analista (a base fixa fica em
    data/parametros_base/, versionada no Git). Guardado exatamente como veio.
    """

    __tablename__ = "parametro_personalizado"

    id = Column(Integer, primary_key=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    codigo = Column(String(20), index=True)  # código do parâmetro, ex.: 04.01
    nome_arquivo = Column(String(255))
    conteudo = Column(Text)
    total_parametros = Column(Integer, default=0)
    hash = Column(String(64), index=True)
    excluido = Column(Boolean, default=False, nullable=False, server_default=sa_false())
    excluido_em = Column(DateTime, nullable=True)
    # Classificação (vazio = deduzida do código: 02.xx -> financeiro...).
    nome = Column(String(255), nullable=True)
    modulos = Column(String(120), nullable=True)
    categoria = Column(String(120), nullable=True)
    descricao = Column(Text, nullable=True)


class AnotacaoBiblioteca(Base):
    """
    Nome, descrição, categoria e módulos que o analista cadastra num item da BASE FIXA de uma
    biblioteca (que fica no Git e não muda pelo site). Vale por cima do que vem do arquivo.
    biblioteca: "parametros" (chave do catálogo) ou "xml" ("grupo/arquivo" ou "id:N").
    """

    __tablename__ = "anotacao_biblioteca"
    __table_args__ = (UniqueConstraint("biblioteca", "chave", name="uq_anotacao_biblioteca"),)

    id = Column(Integer, primary_key=True, index=True)
    biblioteca = Column(String(20), index=True, nullable=False)
    chave = Column(String(255), nullable=False)
    nome = Column(String(255), nullable=True)
    descricao = Column(Text, nullable=True)
    categoria = Column(String(120), nullable=True)
    modulos = Column(String(120), nullable=True)
    atualizado_em = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Cliente(Base):
    """
    Configuração por cliente (preparação pra multi-cliente / produto).

    `config` é um JSON por módulo do gerador de DataServer, ex.:
      {"glb-usuario": {"codigos_acesso": ["Acesso01", "Acesso02"], "versao_rm": "12.1.2310"}}
    Guarda só configuração -- NUNCA dado pessoal nem credencial. Não há rota
    de escrita aberta: a manutenção é feita por scripts/cliente_config.py.
    """

    __tablename__ = "cliente"

    id = Column(Integer, primary_key=True, index=True)
    codigo = Column(String(50), unique=True, index=True, nullable=False)
    nome = Column(String(200), nullable=True)
    ativo = Column(Boolean, default=True, nullable=False, server_default=sa_true())
    config = Column(Text, nullable=True)  # JSON
    criado_em = Column(DateTime, default=datetime.utcnow)


class CadastroJson(Base):
    """
    Um registro de cadastro do RM no formato JSON do REST DataServer (o que o GET devolve),
    enviado por um analista para reaproveitar em outras bases: séries (Compras, Estoque e
    Faturamento) e tipos de documento (Financeiro). `tipo` diz qual biblioteca.

    `registro` é o JSON já sem os campos de auditoria do RM (RECCREATEDBY...), pronto para
    o POST. Código, nome e coligada ficam em colunas para listar sem abrir o JSON;
    `classificacoes` são etiquetas do analista (ex.: "NF-e", "A pagar"), separadas por vírgula.
    """

    __tablename__ = "cadastro_json"

    id = Column(Integer, primary_key=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, index=True)
    tipo = Column(String(30), index=True, nullable=False)
    codigo = Column(String(120), index=True)
    nome = Column(String(255), nullable=True)
    codcoligada = Column(Integer, nullable=True)
    registro = Column(Text, nullable=False)
    hash = Column(String(64), index=True)
    arquivo_origem = Column(String(255), nullable=True)
    classificacoes = Column(Text, nullable=True)
    descricao = Column(Text, nullable=True)
    excluido = Column(Boolean, default=False, nullable=False, server_default=sa_false())
    excluido_em = Column(DateTime, nullable=True)
