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

# --- Revisao estatica do GPT: 5 testes novos ---
import json as _json

# Teste 10: retorno apos descarte nasce PROPOSTO (duas etapas)
assert r4["estado"] == "proposto", r4
r4 = core.aprovar(r4["id"])  # confirmacao explicita promove
assert r4["estado"] == "oficial"
print("Teste 10 OK: retorno apos descarte nasce proposto e aprova depois")

# Teste 11: promocao por categoria (permitidas e proibidas)
for cat in ("opiniao", "hipotese", "desconhecido"):
    rx = core.criar(f"Registro de {cat}", cat, "ia")
    try:
        core.aprovar(rx["id"])
        raise AssertionError(f"{cat} nao deveria promover")
    except ValueError:
        pass
    assert core.obter(rx["id"])["estado"] == "proposto"
rf = core.criar("SQLite vem no Python", "fato", "fonte_externa",
                confianca=0.95, fonte_ref="docs.python.org",
                evidencias=["modulo sqlite3 da biblioteca padrao"])
assert core.aprovar(rf["id"])["estado"] == "oficial"
print("Teste 11 OK: opiniao/hipotese/desconhecido nao promovem; fato sim")

# Teste 12: importacao preserva TODOS os campos e eventos
core.exportar_json(JSON)
if os.path.exists(BANCO2):
    os.remove(BANCO2)
core3 = MemoryCore.importar_json(JSON, BANCO2)
assert core3.listar() == core.listar()
for r in core.listar():
    assert core3.historico(r["id"]) == core.historico(r["id"])
assert core3.obter(rf["id"])["fonte_ref"] == "docs.python.org"
core3.fechar()
print("Teste 12 OK: importacao preservou campos, procedencia e eventos")

# Teste 13: falha transacional sem alteracoes parciais
# JSON valido na estrutura, mas com evento apontando pra registro inexistente
dados = _json.load(open(JSON, encoding="utf-8"))
dados["eventos"].append({"id": 99999, "registro_id": 88888, "tipo": "x",
                         "detalhe": "", "ator": "ia",
                         "criado_em": "2026-12-28T00:00:00+00:00"})
_json.dump(dados, open("teste_falho.json", "w", encoding="utf-8"))
if os.path.exists("teste_falho.db"):
    os.remove("teste_falho.db")
try:
    MemoryCore.importar_json("teste_falho.json", "teste_falho.db")
    raise AssertionError("importacao deveria falhar")
except sqlite3.IntegrityError:
    pass
core_falho = MemoryCore("teste_falho.db")
assert core_falho.listar() == []  # nada parcial ficou
core_falho.fechar()
print("Teste 13 OK: falha transacional sem dados parciais")

# Teste 14: JSON invalido e versao incompativel sao recusados
open("teste_invalido.json", "w").write("{isso nao e json")
try:
    MemoryCore.importar_json("teste_invalido.json", "teste_x.db")
    raise AssertionError("JSON invalido deveria falhar")
except _json.JSONDecodeError:
    pass
_json.dump({"versao": "memory-core-9.9", "registros": [], "eventos": []},
           open("teste_versao.json", "w"))
try:
    MemoryCore.importar_json("teste_versao.json", "teste_x.db")
    raise AssertionError("versao incompativel deveria falhar")
except ValueError:
    pass
for arq in ("teste_falho.json", "teste_falho.db", "teste_invalido.json",
            "teste_versao.json", "teste_x.db"):
    if os.path.exists(arq):
        os.remove(arq)
print("Teste 14 OK: JSON invalido e versao incompativel recusados")

# --- Ultima revisao: fato com procedencia + validacao completa ---
# Teste 15: fato sem procedencia minima nao vira oficial
# (textos diferentes por cenario: deduplicacao nao pode mascarar o teste)
cenarios = [
    ("Fato sem fonte nem evidencia", {}),
    ("Fato so com fonte, sem evidencia", {"fonte_ref": "site x"}),
    ("Fato so com evidencia, sem fonte", {"evidencias": ["print"]}),
    ("Fato com evidencia malformada texto",
     {"fonte_ref": "site x", "evidencias": "texto qualquer"}),
    ("Fato com evidencia malformada numero",
     {"fonte_ref": "site x", "evidencias": [123]}),
]
ids = set()
for texto, kwargs in cenarios:
    fx = core.criar(texto, "fato", "ia", **kwargs)
    ids.add(fx["id"])
    try:
        core.aprovar(fx["id"])
        raise AssertionError(f"{texto}: nao deveria promover")
    except ValueError:
        pass
    assert core.obter(fx["id"])["estado"] == "proposto", texto
assert len(ids) == len(cenarios)  # cada cenario e um registro proprio
print("Teste 15 OK: fato exige fonte_ref + lista de evidencias valida")

# Teste 16: importacao recusa valores invalidos
core.exportar_json(JSON)
base = _json.load(open(JSON, encoding="utf-8"))

def _importa_mutado(mutacao):
    import copy
    dados = copy.deepcopy(base)
    mutacao(dados)
    _json.dump(dados, open("teste_mut.json", "w", encoding="utf-8"))
    if os.path.exists("teste_mut.db"):
        os.remove("teste_mut.db")
    try:
        MemoryCore.importar_json("teste_mut.json", "teste_mut.db")
        return False
    except ValueError:
        return True

assert _importa_mutado(lambda d: d["registros"][0].update(confianca=1.5))
assert _importa_mutado(lambda d: d["registros"][0].update(confianca="alta"))
assert _importa_mutado(lambda d: d["registros"][0].update(evidencias="{quebrado"))
assert _importa_mutado(lambda d: d["registros"][0].update(evidencias=[123]))
assert _importa_mutado(lambda d: d["registros"][0].update(vigencia="eterna"))
assert _importa_mutado(lambda d: [r.update(base_promocao=None)
                                  for r in d["registros"]
                                  if r["estado"] == "oficial"])
assert _importa_mutado(lambda d: [r.update(categoria="hipotese")
                                  for r in d["registros"]
                                  if r["estado"] == "oficial"][:1])
for arq in ("teste_mut.json", "teste_mut.db"):
    if os.path.exists(arq):
        os.remove(arq)
# Evidencias como lista no JSON importam e normalizam pra texto no banco
import copy as _copy
dados_lista = _copy.deepcopy(base)
for r in dados_lista["registros"]:
    ev = _json.loads(r.get("evidencias") or "[]")
    r["evidencias"] = ev if (isinstance(ev, list)
                             and all(isinstance(x, str) for x in ev)) else []
_json.dump(dados_lista, open("teste_lista.json", "w", encoding="utf-8"))
if os.path.exists("teste_lista.db"):
    os.remove("teste_lista.db")
core_lista = MemoryCore.importar_json("teste_lista.json", "teste_lista.db")
assert len(core_lista.listar()) == len(core.listar())
assert all(isinstance(r["evidencias"], str) for r in core_lista.listar())
core_lista.fechar()
for arq in ("teste_lista.json", "teste_lista.db"):
    if os.path.exists(arq):
        os.remove(arq)
print("Teste 16 OK: importacao valida confianca, evidencias, vigencia"
      " e consistencia de oficiais")

# Teste 17: importacao recusa fato oficial com evidencias=[""]
core.exportar_json(JSON)
dados_vazio = _json.load(open(JSON, encoding="utf-8"))
for r in dados_vazio["registros"]:
    if r["categoria"] == "fato" and r["estado"] == "oficial":
        r["evidencias"] = [""]
_json.dump(dados_vazio, open("teste_vazio.json", "w", encoding="utf-8"))
if os.path.exists("teste_vazio.db"):
    os.remove("teste_vazio.db")
try:
    MemoryCore.importar_json("teste_vazio.json", "teste_vazio.db")
    raise AssertionError("fato oficial com evidencia vazia deveria recusar")
except ValueError:
    pass
for arq in ("teste_vazio.json", "teste_vazio.db"):
    if os.path.exists(arq):
        os.remove(arq)
print("Teste 17 OK: fato oficial com evidencias=[''] recusado na importacao")

# Teste 18: confianca validada ja na criacao
for invalida in (1.5, -0.1, "alta", True):
    try:
        core.criar(f"Confianca invalida {invalida}", "opiniao", "ia",
                    confianca=invalida)
        raise AssertionError(f"confianca {invalida!r} deveria recusar")
    except ValueError:
        pass
for valida in (None, 0, 0.5, 1):
    rv = core.criar(f"Confianca valida {valida}", "opiniao", "ia",
                    confianca=valida)
    assert rv["confianca"] == valida
print("Teste 18 OK: confianca validada na criacao (None ou 0..1, sem bool)")

print(f"\n{ok}/5 principais + 2 extras + 4 revisao + 5 estatica + 2 finais"
      " + 2 ultimos aprovados. Memory Core 0.1 APROVADO!")
core.fechar()
core2.fechar()
