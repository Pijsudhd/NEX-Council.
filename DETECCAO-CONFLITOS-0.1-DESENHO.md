# NEX Council — Detecção de Conflitos 0.1 (desenho)

> Status: desenho para revisão do conselho. Memory Core 0.1 aprovado e
> intocado; este módulo vive ao lado dele, nunca dentro dele.

## Princípio

Conflito não é discordância. Conflito é quando duas afirmações sobre o
mesmo assunto, no mesmo escopo e contexto, não podem ser verdadeiras ao
mesmo tempo — e pelo menos uma delas é oficial ou foi dita pelo Hiro.

- Fato se prova, preferência se pergunta, decisão se respeita.
- Repetição e concordância entre IAs não resolvem nem criam conflito.
- Na dúvida, não é conflito: é proposta esperando revisão.

## O que conta como conflito

Um candidato a conflito precisa passar nos 4 portões:

1. **Mesmo assunto**: mesma chave de assunto (ver abaixo).
2. **Mesmo escopo e contexto**: "offline sem conexão" e "online com
   conexão" coexistem, não conflitam.
3. **Incompatibilidade real**: valores que se excluem (ex.: "funcionar
   offline" vs "exigir internet"), não apenas textos diferentes.
4. **Peso**: contesta registro oficial ou declaração do Hiro. Duas
   propostas de IA discordando entre si não geram conflito, só ficam
   propostas.

Fora do conflito:
- Linguagem incerta ("acho que", "talvez", "por enquanto") → proposta
  temporária, sem conflito.
- Categorias diferentes não conflitam entre si (opinião vs fato não é
  conflito; fato com procedência vence sem cerimônia).
- Hipótese/desconhecido nunca geram conflito contra oficial.

## Chave de assunto

O Memory Core deduplica por texto; conflito precisa de assunto, não de
texto igual. Proposta: campo `assunto` opcional no registro novo, sugerido
por quem propõe (IA ou Hiro), normalizado como a chave atual. Sem assunto
declarado, o detector não inventa: marca "assunto desconhecido" e não
gera conflito (só entra na fila de revisão comum).

## Estados do conflito

`detectado` → `aguardando_hiro` → `resolvido` | `descartado`

- Detectado: o módulo achou os 4 portões; nada muda nos registros.
- Aguardando Hiro: só quando afeta a próxima ação ou só ele resolve.
  Senão, fica detectado em silêncio, na fila de revisão (máx. 4 por vez,
  como já desenhado).
- Resolvido: Hiro escolhe um lado, funde, ou declara mudança de ideia.
  O perdedor vira vigência `substituida` (nunca apagado); o vencedor
  segue oficial com base de promoção atualizada citando a resolução.
- Descartado: Hiro diz "não é conflito" (ex.: contextos diferentes que o
  detector não viu). O par nunca volta a ser sugerido como conflito.

## Resolução por categoria

| Categoria   | Como resolve                                              |
|-------------|-----------------------------------------------------------|
| Fato        | Evidência nova com procedência; sem evidência, o oficial fica |
| Preferência | Pergunta ao Hiro, uma pergunta curta, os dois lados e quem disse |
| Decisão     | A decisão oficial vale até o Hiro substituí-la com motivo novo |

Mudança de ideia explícita ("mudei de ideia") não é conflito: substitui
direto, com histórico. Contradição sem explicação é conflito e pergunta.

## Vigência entra em cena

Este módulo é quem usa a vigência que o Memory Core só guardava:
`ativa`, `substituida`, `em_conflito` (enquanto aguarda), `temporaria`
(proposta com prazo/contexto passageiro, expira sem promover).

## Interface mínima (sem tocar no Memory Core)

Novo arquivo `conflict_detector.py`, usando só a API pública do core
(`listar`, `obter`, `historico`) mais uma tabela própria `conflitos`
(registro_a, registro_b, motivo, estado, criado_em, resolvido_em,
resolucao). Escrita nos registros só via métodos novos e explícitos
(`marcar_em_conflito`, `substituir`) — se isso exigir mexer no core,
volta pro conselho antes.

Funções propostas:
- `detectar(core)` → lista de conflitos novos (idempotente: rodar de
  novo não duplica nem ressuscita descartados).
- `pendentes()` → fila pra revisão, máx. 4, com os dois lados e origens.
- `resolver(id, escolha, ator="hiro")` → aplica vigência + histórico.
- `descartar_conflito(id, ator="hiro")` → cala o par pra sempre.

## Testes planejados (antes de codar, o conselho aprova a lista)

1. Offline vs online em contextos diferentes → sem conflito.
2. Preferência oficial vs proposta contrária no mesmo contexto → conflito.
3. Duas propostas de IA discordando → sem conflito.
4. "Talvez" contradizendo oficial → temporária, sem conflito.
5. Hiro resolve → perdedor substituído, histórico completo.
6. Hiro descarta conflito → par nunca volta.
7. Rodar detectar() duas vezes → nada duplica.
8. Fato oficial vs fato novo sem procedência → oficial fica, sem troca.

## Fora do escopo 0.1

Classificador inteligente de assunto, detecção semântica por embeddings,
resolução automática, notificações fora do app. Primeiro a regra clara,
depois a inteligência.

## Conectores (planejamento, sem mudança)

OpenAI e Meta seguem no planejamento do NEX Council: são as portas de
entrada das IAs participantes no app. Nenhuma decisão nova aqui; quando o
app começar, cada conector entra com histórico separado e sem acesso à
memória interna um do outro, como já desenhado.
