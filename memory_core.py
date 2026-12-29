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
"""

import json
import sqlite3
import unicodedata
from datetime import datetime, timezone

CATEGORIAS = {"fato", "preferencia", "decisao", "opiniao", "hipotese", "desconhecido"}
ORIGENS = {"hiro", "ia", "fonte_externa", "conselho"}
ESTADOS = {"proposto", "oficial", "descartado"}
VIGENCIAS = {"ativa", "substituida", "em_conflito", "temporaria"}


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
                    criado_em TEXT NOT NULL,
                    atualizado_em TEXT NOT NULL
                )""")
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
    def criar(self, texto, categoria, origem, escopo="geral", contexto=""):
        """Cria um registro. IA sempre nasce 'proposto'.
        Hiro dizendo uma preferencia/decisao nasce 'oficial' (autoridade dele).
        Repeticao da mesma afirmacao pela mesma origem nao cria duplicata
        nem promove: devolve o registro existente."""
        if categoria not in CATEGORIAS:
            raise ValueError(f"categoria invalida: {categoria}")
        if origem not in ORIGENS:
            raise ValueError(f"origem invalida: {origem}")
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
        if origem == "hiro" and categoria in {"preferencia", "decisao"}:
            estado = "oficial"
            base = "declarado pelo Hiro"

        agora = _agora()
        with self.conn:  # transacional: registro + evento juntos ou nada
            cur = self.conn.execute(
                "INSERT INTO registros (texto, chave, categoria, origem, escopo,"
                " contexto, estado, vigencia, base_promocao, criado_em, atualizado_em)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 'ativa', ?, ?, ?)",
                (texto, chave, categoria, origem, escopo, contexto,
                 estado, base, agora, agora))
            rid = cur.lastrowid
            self._evento(rid, "criado", origem, f"estado inicial: {estado}")
            if descartado:
                self._evento(rid, "retorno_apos_descarte", origem,
                             f"assunto descartado antes (registro {descartado['id']})")
        return self.obter(rid)

    # ---------- aprovar / descartar (so o Hiro) ----------
    def aprovar(self, registro_id, ator="hiro"):
        if ator != "hiro":
            raise PermissionError("so o Hiro aprova propostas")
        reg = self.obter(registro_id)
        if reg is None:
            raise ValueError("registro nao existe")
        if reg["estado"] == "oficial":
            return reg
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
        if ator != "hiro":
            raise PermissionError("so o Hiro descarta propostas")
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
            "versao": "memory-core-0.1",
            "exportado_em": _agora(),
            "registros": self.listar(),
            "eventos": [dict(r) for r in self.conn.execute(
                "SELECT * FROM eventos ORDER BY id").fetchall()],
        }
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        return caminho

    @classmethod
    def importar_json(cls, caminho_json, caminho_banco):
        """Reconstroi a memoria inteira (registros + historico) num banco novo."""
        with open(caminho_json, encoding="utf-8") as f:
            dados = json.load(f)
        core = cls(caminho_banco)
        with core.conn:  # tudo ou nada
            for r in dados["registros"]:
                core.conn.execute(
                    "INSERT INTO registros (id, texto, chave, categoria, origem,"
                    " escopo, contexto, estado, vigencia, base_promocao,"
                    " criado_em, atualizado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (r["id"], r["texto"], r["chave"], r["categoria"], r["origem"],
                     r["escopo"], r["contexto"], r["estado"], r["vigencia"],
                     r["base_promocao"], r["criado_em"], r["atualizado_em"]))
            for e in dados["eventos"]:
                core.conn.execute(
                    "INSERT INTO eventos (id, registro_id, tipo, detalhe, ator,"
                    " criado_em) VALUES (?,?,?,?,?,?)",
                    (e["id"], e["registro_id"], e["tipo"], e["detalhe"],
                     e["ator"], e["criado_em"]))
        return core

    def fechar(self):
        self.conn.close()
