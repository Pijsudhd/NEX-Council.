"""Os 5 testes do Memory Core 0.1 + integridade/exportacao.
Rodar: python testes_memory_core.py
"""
import os
import sqlite3

from memory_core import MemoryCore

BANCO = "teste_nex.db"
BANCO2 = "teste_nex_reconstruido.db"
JSON = "teste_export.json"
for arq in (BANCO, BANCO2, JSON):
    if os.path.exists(arq):
        os.remove(arq)

core = MemoryCore(BANCO)
ok = 0

# Teste 1: IA propoe preferencia -> NAO vira oficial
r1 = core.criar("NEX deve funcionar offline", "preferencia", "ia",
                escopo="funcionamento do nucleo", contexto="sem conexao")
assert r1["estado"] == "proposto", r1
print("Teste 1 OK: proposta de IA nao vira oficial")
ok += 1

# Teste 2: Hiro aprova -> vira oficial
r1 = core.aprovar(r1["id"])
assert r1["estado"] == "oficial" and r1["base_promocao"]
print("Teste 2 OK: Hiro aprovou, virou oficial")
ok += 1

# Teste 3: IA repete 10 vezes -> continua nao oficial, sem duplicar
r2 = core.criar("A decisao de usar SQLite foi aprovada", "decisao", "ia")
for _ in range(10):
    r2b = core.criar("A decisao de usar SQLite foi aprovada", "decisao", "ia")
assert r2b["id"] == r2["id"] and r2b["estado"] == "proposto"
assert len([r for r in core.listar() if r["id"] == r2["id"]]) == 1
print("Teste 3 OK: repeticao 10x nao promove nem duplica")
ok += 1

# Teste 4: Hiro descarta -> nao e sugerida novamente
r3 = core.criar("NEX deve ter voz de robo", "preferencia", "ia")
core.descartar(r3["id"])
assert core.obter(r3["id"])["estado"] == "descartado"
assert all(r["id"] != r3["id"] for r in core.listar(estado="proposto"))
print("Teste 4 OK: descartado sai das propostas e nao volta sozinho")
ok += 1

# Teste 5: Hiro retorna ao assunto -> nova proposta com historico
r4 = core.criar("NEX deve ter voz de robo", "preferencia", "hiro")
assert r4["id"] != r3["id"]
tipos = [e["tipo"] for e in core.historico(r4["id"])]
assert "retorno_apos_descarte" in tipos, tipos
print("Teste 5 OK: retorno voluntario cria registro novo com historico")
ok += 1

# Extra 1: historico imutavel (banco recusa apagar evento)
try:
    core.conn.execute("DELETE FROM eventos WHERE registro_id = ?", (r1["id"],))
    core.conn.commit()
    raise AssertionError("deveria ter recusado apagar historico")
except sqlite3.IntegrityError:
    core.conn.rollback()
print("Extra 1 OK: historico imutavel protegido pelo banco")

# Extra 2: exportar JSON e reconstruir a memoria inteira
core.exportar_json(JSON)
core2 = MemoryCore.importar_json(JSON, BANCO2)
assert len(core2.listar()) == len(core.listar())
assert core2.obter(r1["id"])["estado"] == "oficial"
assert len(core2.historico(r1["id"])) == len(core.historico(r1["id"]))
print("Extra 2 OK: exportacao/importacao JSON reconstruiu tudo")

# --- Revisao: 4 testes novos ---
# Teste 6: IA tenta reintroduzir descartado -> ignorado e registrado
antes = len(core.listar())
tentativa = core.criar("NEX deve ter voz de robo", "preferencia", "ia")
assert tentativa["estado"] == "descartado" and len(core.listar()) == antes
assert "retorno_ia_ignorado" in [e["tipo"] for e in core.historico(r3["id"])]
print("Teste 6 OK: IA nao reintroduz assunto descartado")

# Teste 7: registro principal nao pode ser apagado; foreign_keys ligado
fk = core.conn.execute("PRAGMA foreign_keys").fetchone()[0]
assert fk == 1
try:
    core.conn.execute("DELETE FROM registros WHERE id = ?", (r1["id"],))
    core.conn.commit()
    raise AssertionError("deveria ter recusado apagar registro")
except sqlite3.IntegrityError:
    core.conn.rollback()
print("Teste 7 OK: foreign_keys ON e registro protegido contra exclusao")

# Teste 8: deduplicacao contextual (mesmo texto, escopo diferente = outro registro)
a = core.criar("Funcionar offline", "preferencia", "ia", escopo="nucleo")
b = core.criar("Funcionar offline", "preferencia", "ia", escopo="pesquisa")
c = core.criar("Funcionar offline", "opiniao", "ia", escopo="nucleo")
assert len({a["id"], b["id"], c["id"]}) == 3
d = core.criar("Funcionar offline", "preferencia", "ia", escopo="nucleo")
assert d["id"] == a["id"]  # mesmo contexto = duplicata de verdade
print("Teste 8 OK: deduplicacao considera categoria, escopo e contexto")

# Teste 9: proposta descartada nao pode ser aprovada diretamente
try:
    core.aprovar(r3["id"])
    raise AssertionError("deveria ter recusado aprovar descartado")
except ValueError:
    pass
assert core.obter(r3["id"])["estado"] == "descartado"
print("Teste 9 OK: descartado nao aprova direto")

print(f"\n{ok}/5 testes principais + 2 extras + 4 da revisao aprovados."
      " Memory Core 0.1 revisado vive!")
core.fechar()
core2.fechar()
