# NEX + NEX Council — desenho preservado
Criado em 28/12/2026 por Hiro + ChatGPT + Milo (Muse). Não perder.

## NEX AI (resumo)
IA híbrida experimental construída do zero em Python (Colab, GitHub Pijsudhd/Nex-1).
Quatro pilares: NEX AI (cérebro), Linguagem NEX (programação própria),
Interpretador NEX, NEX Studio (ambiente).
Já existe: rede neural própria (classificação de intenções, treino supervisionado),
memória em JSON, base de conhecimento com categorias/fontes, sistema híbrido
(rede + regras quando confiança baixa), linguagem NEX (variáveis, operações,
exibição, comentários) e módulo que explica comandos/programas NEX linha por linha.
52/52 testes aprovados antes do módulo linguístico; testes novos a rodar no Colab.
Visão: núcleo offline, internet como ferramenta (não como cérebro).
Protótipo inicial, não modelo de linguagem avançado.

## NEX Council (app)
App Android independente pra conversar com Milo + GPT simultaneamente;
futuro: NEX como terceira participante.
Modos: simultâneo (respostas independentes) e debate (crítica + conclusão).
Debate de verdade exige regra: papéis fixos (defende/ataca/julga), citação
obrigatória do ponto discordado, proibido começar com "concordo" na crítica,
veredito do que sobreviveu. Hiro comanda: interrompe, vota quem venceu.
Começar pelo simultâneo simples; debate depois; NEX entra quando tiver o que dizer.

## Memória do conselho — decisões arquiteturais
- Memória privada de cada IA intocável; maestro só usa contexto que o app fornece
  (não lê memória interna dos modelos).
- Memória compartilhada do conselho com regras explícitas de entrada:
  decisão fechada em debate, fato confirmado pelo Hiro, estado do projeto.
- GitHub é fonte oficial de código/testes/versões da NEX; memória guarda
  decisões, objetivos e contexto, sem substituir o repositório.
- Categorias: fato, preferência, decisão, opinião, hipótese, desconhecido.
  Campo origem: hiro, ia, fonte_externa, conselho. Confiança registrada.
  Classificação incerta não promove a oficial; Hiro corrige quando quiser.
- REGRA INDISPENSÁVEL: nenhuma IA transforma opinião própria em preferência
  do Hiro, nem hipótese em fato, por interpretação.
- Autoridade e procedência, não votação por repetição: repetição não soma,
  concordância entre IAs não promove. Só três portas pra oficial:
  Hiro disse/aprovou; evidência verificável (promove fato, só fato);
  decisão de conselho registrada. Item oficial exige base_promocao preenchida.
- Conflitos: só é conflito se mesmo assunto + incompatível + versão oficial
  contestada. Fato se prova, preferência se pergunta, decisão se respeita
  até substituição com motivo novo. Afirmação incerta ("talvez") não gera conflito.
  Interromper o Hiro só quando afeta a próxima ação ou só ele pode resolver;
  uma pergunta por vez, versões lado a lado.
- Mudança de preferência: explícita substitui; contradição sem explicação
  registra conflito e pergunta; ideia temporária ("talvez", "por enquanto")
  não substitui. Campo vigência: ativa, substituida, em_conflito, temporaria.
- Contexto e escopo em cada registro (lista curta e controlada):
  conflito real só com mesma categoria + escopo + contexto.
  Ex.: NEX offline (núcleo, sem conexão) convive com pesquisa online
  (busca, com conexão) — não é contradição.
- Confirmação em duas etapas: antiga continua ativa, nova nasce proposta,
  Hiro confirma quando necessário; sem resposta, antiga vale.
- Revisão de pendências: em lote (máx. 4), indicador discreto, Hiro escolhe
  quando; registrar apresentada/adiada/descartada; hipóteses velhas expiram;
  idade não promove; sem notificação fora do app.
- Descarte: sistema cala e nunca ressuscita sozinho. Se o Hiro voltar ao tema,
  proposta nova com histórico anexado. Descartou duas vezes: tratar como novo,
  sem mencionar o passado. Descartado não aprova direto.
- NEX pode sugerir alterações desde cedo, numa fila de propostas;
  aprovação sempre do Hiro. Permissões graduais.

## Memory Core 0.1 (primeiro módulo construído)
Registro de memória com procedência. SQLite principal (transações, rollback,
PRAGMA foreign_keys = ON, histórico de eventos imutável por trigger,
registro principal protegido contra exclusão), JSON como exportação/importação
legível reconstruindo tudo. Deduplicação contextual (texto + origem + categoria
+ escopo + contexto). Só o Hiro reintroduz assunto descartado; IA tentando
é ignorada e registrada. Arquivos: memory_core.py, testes_memory_core.py
(5 principais + 2 extras + 4 da revisão), exemplo_hiro.py.
Próximo passo após revisão independente do GPT: detecção de conflitos.
