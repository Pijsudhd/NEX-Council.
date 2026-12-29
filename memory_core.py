"""
NEX Council - Memory Core 0.1
Registro de memoria com procedencia e autoridade.

Regras centrais (desenhadas por Hiro + GPT + Milo):
- Opiniao de IA nunca vira preferencia do Hiro.
- Hipotese nunca vira fato por interpretacao.
- Repeticao nao promove: autoridade vem da origem e da evidencia.
- Descartar cala o sistema; retorno voluntario traz historico.
- Historico de eventos e imutavel: nada e apagado, tudo deixa rastro.

Banco principal: SQLite (transacoes com rollback automatico).
Exportacao/importacao: JSON legivel, com todos os campos e historico.
Compativel com Python no Android (so biblioteca padrao).

LIMITACAO DE AUTORIZACAO (conhecida e aceita nesta versao):
os parametros ator="hiro" e origem="hiro" sao DECLARACOES de quem chama,
nao autenticacao real. Qualquer codigo com acesso ao modulo pode declarar
ser o Hiro. A arquitetura ja isola essas verificacoes num ponto so
(_exigir_hiro) para uma camada de autorizacao futura (ex.: o app Android
confirmar identidade antes de chamar aprovar/descartar) substituir a
declaracao por prova, sem mudar as regras de negocio.

VIGENCIA: campo existe (ativa/substituida/em_conflito/temporaria), mas as
operacoes completas de substituicao, temporariedade e conflito ficam para
o modulo de deteccao de conflitos. Nesta versao, vigencia nasce 'ativa'.
"""

import json
import sqlite3
import unicodedata
from datetime import datetime, timezone

CATEGORIAS = {"fato", "preferencia", "decisao", "opiniao", "hipotese", "desconhecido"}
ORIGENS = {"hiro", "ia", "fonte_externa", "conselho"}
ESTADOS = {"proposto", "oficial", "descartado"}
VIGENCIAS = {"ativa", "substituida", "em_conflito", "temporaria"}
# Promocao por categoria: so estas podem virar 'oficial' via aprovar().
# Opiniao/hipotese/desconhecido nunca viram oficial por aprovacao:
# opiniao continua opiniao, hipotese precisa virar fato com evidencia
# (novo registro), desconhecido precisa ser classificado antes.
CATEGORIAS_PROMOVIVEIS = {"preferencia", "decisao", "fato"}
VERSAO_FORMATO = "memory-core-0.1"


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalizar(texto):
    """Chave de deduplicacao: minusculas, sem acento, espacos simples."""
    texto = unicodedata.normalize("NFKD", texto.lower().strip())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.split())


class MemoryCore:
    def __init__(self, caminho_banco="nex_memory.db"):
        self.conn = sqlite3.connect(caminho_banco)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._criar_tabelas()

    # ---------- estrutura ----------
    def _criar_tabelas(self):
        with self.conn:  # transacao: ou cria tudo, ou nada
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS registros (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    texto TEXT NOT NULL,
                    chave TEXT NOT NULL,
                    categoria TEXT NOT NULL,
                    origem TEXT NOT NULL,
                    escopo TEXT NOT NULL DEFAULT 'geral',
                    contexto TEXT NOT NULL DEFAULT '',
                    estado TEXT NOT NULL DEFAULT 'proposto',
                    vigencia TEXT NOT NULL DEFAULT 'ativa',
                    base_promocao TEXT,
                    confianca REAL,
                    fonte_ref TEXT,
                    evidencias TEXT NOT NULL DEFAULT '[]',
                    criado_em TEXT NOT NULL,
                    atualizado_em TEXT NOT NULL
                )""")
            # Migracao leve pra bancos criados antes dos campos de procedencia
            colunas = {r[1] for r in self.conn.execute(
                "PRAGMA table_info(registros)").fetchall()}
            for nome, tipo in (("confianca", "REAL"), ("fonte_ref", "TEXT"),
                               ("evidencias", "TEXT NOT NULL DEFAULT '[]'")):
                if nome not in colunas:
                    self.conn.execute(
                        f"ALTER TABLE registros ADD COLUMN {nome} {tipo}")
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS eventos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    registro_id INTEGER NOT NULL REFERENCES registros(id),
                    tipo TEXT NOT NULL,
                    detalhe TEXT NOT NULL DEFAULT '',
                    ator TEXT NOT NULL,
                    criado_em TEXT NOT NULL
                )""")
            # Historico imutavel: banco recusa UPDATE/DELETE em eventos
            self.conn.execute("""
                CREATE TRIGGER IF NOT EXISTS eventos_sem_update
                BEFORE UPDATE ON eventos
                BEGIN SELECT RAISE(ABORT, 'historico imutavel'); END""")
            self.conn.execute("""
                CREATE TRIGGER IF NOT EXISTS eventos_sem_delete
                BEFORE DELETE ON eventos
                BEGIN SELECT RAISE(ABORT, 'historico imutavel'); END""")
            # Registro principal tambem nao pode ser apagado:
            # descartar muda o estado, nunca apaga a linha.
            self.conn.execute("""
                CREATE TRIGGER IF NOT EXISTS registros_sem_delete
                BEFORE DELETE ON registros
                BEGIN SELECT RAISE(ABORT, 'registro nao pode ser apagado'); END""")

    def _evento(self, registro_id, tipo, ator, detalhe=""):
        self.conn.execute(
            "INSERT INTO eventos (registro_id, tipo, detalhe, ator, criado_em)"
            " VALUES (?, ?, ?, ?, ?)",
            (registro_id, tipo, detalhe, ator, _agora()))

    # ---------- criar ----------
    @staticmethod
    def _exigir_hiro(ator, acao):
        """Ponto unico de autorizacao (hoje: declaracao; futuro: prova)."""
        if ator != "hiro":
            raise PermissionError(f"so o Hiro pode {acao}")

    def criar(self, texto, categoria, origem, escopo="geral", contexto="",
              confianca=None, fonte_ref=None, evidencias=None):
        """Cria um registro. IA sempre nasce 'proposto'.
        Hiro dizendo uma preferencia/decisao nova nasce 'oficial'.
        EXCECAO (duas etapas): retorno apos descarte nasce 'proposto'
        mesmo vindo do Hiro, esperando confirmacao explicita via aprovar().
        Repeticao nao cria duplicata nem promove: devolve o existente.
        confianca (0..1), fonte_ref e evidencias (lista) sao procedencia,
        especialmente pra fatos externos."""
        if categoria not in CATEGORIAS:
            raise ValueError(f"categoria invalida: {categoria}")
        if origem not in ORIGENS:
            raise ValueError(f"origem invalida: {origem}")
        if confianca is not None and (
                not isinstance(confianca, (int, float))
                or isinstance(confianca, bool)
                or not 0 <= confianca <= 1):
            raise ValueError("confianca deve ser None ou numero entre 0 e 1")
        chave = _normalizar(texto)
        # Deduplicacao contextual: mesmo texto em categoria/escopo/contexto
        # diferente e afirmacao diferente, nao duplicata.
        escopo_n = _normalizar(escopo)
        contexto_n = _normalizar(contexto)

        existente = None
        for cand in self.conn.execute(
                "SELECT * FROM registros WHERE chave = ? AND origem = ?"
                " AND categoria = ? AND estado != 'descartado' ORDER BY id",
                (chave, origem, categoria)).fetchall():
            if (_normalizar(cand["escopo"]) == escopo_n
                    and _normalizar(cand["contexto"]) == contexto_n):
                existente = cand
                break
        if existente:
            with self.conn:
                self._evento(existente["id"], "repeticao_ignorada", origem,
                             "mesma afirmacao repetida; sem promocao")
            return dict(existente)

        # Descartado antes (mesmo contexto)? So o Hiro pode reintroduzir.
        # IA tentando: ignora a tentativa, registra o evento no descartado
        # e devolve o registro descartado, sem criar nada novo.
        descartado = None
        for cand in self.conn.execute(
                "SELECT * FROM registros WHERE chave = ? AND categoria = ?"
                " AND estado = 'descartado' ORDER BY id DESC",
                (chave, categoria)).fetchall():
            if (_normalizar(cand["escopo"]) == escopo_n
                    and _normalizar(cand["contexto"]) == contexto_n):
                descartado = cand
                break
        if descartado and origem != "hiro":
            with self.conn:
                self._evento(descartado["id"], "retorno_ia_ignorado", origem,
                             "IA tentou reintroduzir assunto descartado")
            return dict(descartado)

        estado = "proposto"
        base = None
        if (origem == "hiro" and categoria in {"preferencia", "decisao"}
                and not descartado):
            estado = "oficial"
            base = "declarado pelo Hiro"
        # Retorno apos descarte: nasce proposto (duas etapas), mesmo do Hiro.

        agora = _agora()
        with self.conn:  # transacional: registro + evento juntos ou nada
            cur = self.conn.execute(
                "INSERT INTO registros (texto, chave, categoria, origem, escopo,"
                " contexto, estado, vigencia, base_promocao, confianca,"
                " fonte_ref, evidencias, criado_em, atualizado_em)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 'ativa', ?, ?, ?, ?, ?, ?)",
                (texto, chave, categoria, origem, escopo, contexto,
                 estado, base, confianca, fonte_ref,
                 json.dumps(evidencias or [], ensure_ascii=False),
                 agora, agora))
            rid = cur.lastrowid
            self._evento(rid, "criado", origem, f"estado inicial: {estado}")
            if descartado:
                self._evento(rid, "retorno_apos_descarte", origem,
                             f"assunto descartado antes (registro {descartado['id']})")
        return self.obter(rid)

    # ---------- aprovar / descartar (so o Hiro) ----------
    def aprovar(self, registro_id, ator="hiro"):
        self._exigir_hiro(ator, "aprovar propostas")
        reg = self.obter(registro_id)
        if reg is None:
            raise ValueError("registro nao existe")
        if reg["estado"] == "oficial":
            return reg
        if reg["categoria"] not in CATEGORIAS_PROMOVIVEIS:
            with self.conn:
                self._evento(registro_id, "promocao_categoria_recusada", ator,
                             f"categoria '{reg['categoria']}' nao vira oficial")
            raise ValueError(
                f"categoria '{reg['categoria']}' nao pode ser promovida a"
                " oficial; opiniao continua opiniao, hipotese precisa de"
                " evidencia virando fato, desconhecido precisa classificar")
        if reg["categoria"] == "fato":
            # Regra minima de procedencia pra fato virar oficial:
            # fonte_ref preenchida E pelo menos uma evidencia registrada.
            # ATENCAO: registrar procedencia NAO e verificar a evidencia.
            # Quem aprova (Hiro) assume que conferiu a fonte; o sistema
            # so garante que a procedencia esta registrada e rastreavel.
            try:
                evidencias = json.loads(reg["evidencias"] or "[]")
            except (ValueError, TypeError):
                evidencias = []
            evidencias_validas = (
                isinstance(evidencias, list) and len(evidencias) > 0
                and all(isinstance(x, str) and x.strip() for x in evidencias))
            if not (reg["fonte_ref"] and str(reg["fonte_ref"]).strip()) \
                    or not evidencias_validas:
                with self.conn:
                    self._evento(registro_id, "promocao_fato_recusada", ator,
                                 "fato sem fonte_ref/evidencias suficientes")
                raise ValueError(
                    "fato so vira oficial com fonte_ref e pelo menos uma"
                    " evidencia registrada (procedencia registrada nao e"
                    " evidencia verificada; conferir e papel de quem aprova)")
        if reg["estado"] == "descartado":
            # Descartado nao aprova direto: so volta se o Hiro
            # reintroduzir o assunto (retorno voluntario).
            with self.conn:
                self._evento(registro_id, "aprovacao_descartado_recusada", ator,
                             "descartado nao pode ser aprovado diretamente")
            raise ValueError(
                "registro descartado nao pode ser aprovado diretamente;"
                " reintroduza o assunto para criar uma nova proposta")
        with self.conn:
            self.conn.execute(
                "UPDATE registros SET estado = 'oficial',"
                " base_promocao = 'aprovado pelo Hiro', atualizado_em = ?"
                " WHERE id = ?", (_agora(), registro_id))
            self._evento(registro_id, "aprovado", ator)
        return self.obter(registro_id)

    def descartar(self, registro_id, ator="hiro"):
        self._exigir_hiro(ator, "descartar propostas")
        reg = self.obter(registro_id)
        if reg is None:
            raise ValueError("registro nao existe")
        with self.conn:
            self.conn.execute(
                "UPDATE registros SET estado = 'descartado', atualizado_em = ?"
                " WHERE id = ?", (_agora(), registro_id))
            self._evento(registro_id, "descartado", ator,
                         "sistema nao sugere novamente")
        return self.obter(registro_id)

    # ---------- consultar ----------
    def obter(self, registro_id):
        row = self.conn.execute(
            "SELECT * FROM registros WHERE id = ?", (registro_id,)).fetchone()
        return dict(row) if row else None

    def listar(self, estado=None):
        if estado:
            rows = self.conn.execute(
                "SELECT * FROM registros WHERE estado = ? ORDER BY id",
                (estado,)).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM registros ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def historico(self, registro_id):
        rows = self.conn.execute(
            "SELECT * FROM eventos WHERE registro_id = ? ORDER BY id",
            (registro_id,)).fetchall()
        return [dict(r) for r in rows]

    # ---------- exportar / importar JSON ----------
    def exportar_json(self, caminho):
        dados = {
            "versao": VERSAO_FORMATO,
            "exportado_em": _agora(),
            "registros": self.listar(),
            "eventos": [dict(r) for r in self.conn.execute(
                "SELECT * FROM eventos ORDER BY id").fetchall()],
        }
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        return caminho

    @staticmethod
    def _validar_importacao(dados):
        if not isinstance(dados, dict):
            raise ValueError("arquivo invalido: esperado objeto JSON")
        if dados.get("versao") != VERSAO_FORMATO:
            raise ValueError(
                f"versao incompativel: {dados.get('versao')!r}"
                f" (esperado {VERSAO_FORMATO!r})")
        for chave in ("registros", "eventos"):
            if not isinstance(dados.get(chave), list):
                raise ValueError(f"estrutura invalida: '{chave}' deve ser lista")
        campos_reg = {"id", "texto", "chave", "categoria", "origem", "escopo",
                      "contexto", "estado", "vigencia", "base_promocao",
                      "criado_em", "atualizado_em"}
        for r in dados["registros"]:
            if not isinstance(r, dict) or not campos_reg.issubset(r):
                raise ValueError("estrutura invalida: registro sem campos")
            if r["categoria"] not in CATEGORIAS or r["origem"] not in ORIGENS \
                    or r["estado"] not in ESTADOS:
                raise ValueError("estrutura invalida: valor fora do dominio")
            if r["vigencia"] not in VIGENCIAS:
                raise ValueError("estrutura invalida: vigencia fora do dominio")
            conf = r.get("confianca")
            if conf is not None and (not isinstance(conf, (int, float))
                                     or isinstance(conf, bool)
                                     or not 0 <= conf <= 1):
                raise ValueError("estrutura invalida: confianca fora de 0..1")
            ev = r.get("evidencias", "[]")
            if isinstance(ev, str):
                try:
                    ev = json.loads(ev)
                except ValueError:
                    raise ValueError("estrutura invalida: evidencias nao e JSON")
            if not isinstance(ev, list) \
                    or not all(isinstance(x, str) for x in ev):
                raise ValueError(
                    "estrutura invalida: evidencias deve ser lista de textos")
            ev_validas = len(ev) > 0 and all(x.strip() for x in ev)
            if r["estado"] == "oficial":
                if not (r["base_promocao"]
                        and str(r["base_promocao"]).strip()):
                    raise ValueError(
                        "inconsistente: oficial sem base_promocao")
                if r["categoria"] not in CATEGORIAS_PROMOVIVEIS:
                    raise ValueError(
                        "inconsistente: categoria nao promovivel como oficial")
                if r["categoria"] == "fato" and (
                        not (r.get("fonte_ref")
                             and str(r["fonte_ref"]).strip())
                        or not ev_validas):
                    raise ValueError(
                        "inconsistente: fato oficial sem procedencia minima")
        campos_ev = {"id", "registro_id", "tipo", "detalhe", "ator", "criado_em"}
        for e in dados["eventos"]:
            if not isinstance(e, dict) or not campos_ev.issubset(e):
                raise ValueError("estrutura invalida: evento sem campos")

    @classmethod
    def importar_json(cls, caminho_json, caminho_banco):
        """Reconstroi a memoria inteira num banco novo.
        Valida versao/estrutura ANTES de abrir o banco; em falha,
        fecha a conexao e nao deixa dados parciais (transacao unica)."""
        with open(caminho_json, encoding="utf-8") as f:
            dados = json.load(f)  # JSON invalido levanta aqui, sem banco
        cls._validar_importacao(dados)
        core = cls(caminho_banco)
        try:
            with core.conn:  # tudo ou nada
                for r in dados["registros"]:
                    core.conn.execute(
                        "INSERT INTO registros (id, texto, chave, categoria,"
                        " origem, escopo, contexto, estado, vigencia,"
                        " base_promocao, confianca, fonte_ref, evidencias,"
                        " criado_em, atualizado_em)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (r["id"], r["texto"], r["chave"], r["categoria"],
                         r["origem"], r["escopo"], r["contexto"], r["estado"],
                         r["vigencia"], r["base_promocao"],
                         r.get("confianca"), r.get("fonte_ref"),
                         # Normaliza: lista ou texto JSON viram texto JSON
                         json.dumps(
                             json.loads(r["evidencias"])
                             if isinstance(r.get("evidencias"), str)
                             else r.get("evidencias", []),
                             ensure_ascii=False),
                         r["criado_em"], r["atualizado_em"]))
                for e in dados["eventos"]:
                    core.conn.execute(
                        "INSERT INTO eventos (id, registro_id, tipo, detalhe,"
                        " ator, criado_em) VALUES (?,?,?,?,?,?)",
                        (e["id"], e["registro_id"], e["tipo"], e["detalhe"],
                         e["ator"], e["criado_em"]))
        except Exception:
            core.fechar()  # nao deixa conexao aberta nem importacao parcial
            raise
        return core

    def fechar(self):
        self.conn.close()
