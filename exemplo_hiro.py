"""Exemplo de uso pro Hiro executar.
Rodar: python exemplo_hiro.py
"""
from memory_core import MemoryCore

core = MemoryCore("nex_memory.db")

# Voce declara uma preferencia: ja nasce oficial (autoridade sua)
core.criar("NEX deve funcionar offline", "preferencia", "hiro",
           escopo="funcionamento do nucleo", contexto="sem conexao")

# Uma IA propoe algo: nasce como proposta, esperando voce
proposta = core.criar("NEX deve pesquisar na internet quando houver conexao",
                      "preferencia", "ia",
                      escopo="busca de informacao", contexto="com conexao")
print("Proposta da IA:", proposta["texto"], "->", proposta["estado"])

# Voce aprova
core.aprovar(proposta["id"])
print("Depois da sua aprovacao ->", core.obter(proposta["id"])["estado"])

# Ver tudo que e oficial
print("\nMemoria oficial do conselho:")
for r in core.listar(estado="oficial"):
    print(f"  [{r['categoria']}] {r['texto']} (origem: {r['origem']},"
          f" escopo: {r['escopo']})")

# Exportar pra ler em JSON
core.exportar_json("memoria_exportada.json")
print("\nExportado para memoria_exportada.json")
core.fechar()
