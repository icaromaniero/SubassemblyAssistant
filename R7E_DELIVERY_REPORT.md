# Solo Reforçado em Aterro r7e — entrega experimental

As especificações derivadas da base corporativa são mantidas no ambiente autorizado.


Data: 26/11/2026. A aplicação real conclui o escopo computacional dos Sprints
05 e 06. Os PKTs passaram na validação estrutural. A homologação funcional
no SAC e no Civil 3D permanece pendente.

| Etapa | PKT em `artifacts/r7e/` | Nós / arestas | SHA-256 |
|---|---|---:|---|
| A | `SoloReforcado_Aterro_r7e_03_EXPERIMENTAL.pkt` | 191 / 264 | `734945e8ec30709edda287d1534c1b04682d1810b105d9661ee69577b06c3301` |
| B | `SoloReforcado_Aterro_r7e_30_EXPERIMENTAL.pkt` | 326 / 453 | `c2ffb8942985b72e67ef4154bca4ea80cbb89f7fbe9888b8716d31aca12ea3d3` |

A etapa de 30 degraus foi gerada após a validação da etapa de três.
As especificações 03 e
30 diferem apenas na quantidade de candidatos.
As segundas gerações produziram PKTs idênticos byte a byte. Os layouts ficaram
sem conflitos e uma segunda organização preservou os bytes do XAML.

## Aplicação na base real

- A base local `tests/fixtures/solo_atual.pkt` permaneceu com SHA-256
  `48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1`.
  A comparação verificou 218 atividades originais byte a byte e preservou
  todos os membros do ZIP além do XAML editado. Todos os defaults da raiz,
  incluindo `DistanciaPlataforma = 2` m, foram mantidos.
- No ramo Roadway, a ordem permanece PerfilEmbutimento, EG e altura fixa.
  A busca EG percorre as faces de cima para baixo. O avanço e a altura do bloco
  definem as faces auxiliares em relação a P1. Cada consulta usa o modelo
  Delta X on Surface a uma distância `DistanciaPlataforma` da respectiva face.
  Sem amostra válida, o fluxo salta a interseção. Com amostra, a interseção
  a 0% é limitada ao segmento vertical. O primeiro acerto segue direto à
  convergência. Sem acerto, o fluxo retorna ao ramo original de altura fixa.
- No acerto EG, P500 fica na extremidade externa e P72 na face, na mesma cota.
  O campo Point Codes de P500 contém somente `[CodigoP99]`, variável String
  inicializada com `PrefixoLado + "99"`. O único Mark Point
  `InicioEmbutimento` executa após P72 e referencia esse ponto.
  P501, `BaseMuro` e `TopoEscavacao` mantiveram os vínculos originais.
- O cálculo do embutimento usa o maior valor entre 0,40 m e 10% da altura
  útil. As regras existentes dos blocos inteiros e de meia altura mantiveram
  suas expressões e atividades. A busca antecede esse cálculo e não depende
  da altura final. O ramo Layout foi preservado e os novos rótulos estão em pt-BR.

## Diagnósticos e testes

| Verificação | Base | 03 | 30 |
|---|---:|---:|---:|
| IDs geométricos reutilizados | 1 | 1 | 1 |
| Disponibilidade estática não comprovada | 158 | 100 | 100 |
| Erros estruturais | 0 | 0 | 0 |

A comparação usa o mesmo analisador atualizado para os três arquivos.
Em cada PKT, 98 avisos de disponibilidade são herdados, 60 deixaram de ser
emitidos e dois são novos. Os novos avisos correspondem a AP901 e P500 na
expressão de convergência que seleciona um deles com `If`. A verificação
estrutural confirmou as arestas que levam da solução EG a P500 e dos ramos
de perfil e altura fixa a AP901. O analisador estático não correlaciona o
valor de `R7eDegrau` ao caminho executado. A execução dessa seleção e a
realização geométrica do embutimento, especialmente no limite de 30 blocos,
devem ser conferidas no Autodesk.

Passaram **64 testes unitários e 14 integrações**. Duas integrações ainda
dependem do manifesto histórico ausente. Os testes numéricos cobriram o
primeiro, intermediários e o último degrau, limite comum entre faces,
superfície ausente, amostra ausente, inclinações de ambos os sinais,
orientação espelhada, larguras de 0,75 a 4,20 m e o limiar de embutimento
em 4 m de altura útil. Consulte a
[matriz de homologação](docs/R7E_AUTODESK_SCENARIOS.md) para os ensaios de campo.

## Motor e reprodução

O commit `9a289e1` adicionou suporte genérico a sequências nativas agrupadas,
guardas e destinos de fallback, vinculação tipada, edição por ActivityId,
movimentação de marcadores e análise ordenada de Sequence. O limite de
profundidade do parser passou a 320 níveis para acomodar a busca serializada,
mantendo a rejeição de documentos acima desse limite. O commit `3aaf133`
registra as especificações, o verificador e a matriz de cenários.

Os modelos vêm da base fixada por hash e do exemplar nativo Trativod,
usado para CreateAuxLink e fixado por hash em ambas as especificações.
A compilação usa o checkout com as extensões do schema v1. O wheel 0.6.0
publicado na entrega anterior permanece como artefato daquela revisão.

Na raiz do repositório, com os fixtures fixados pela especificação:

```sh
python tools/verify_r7e.py --base tests/fixtures/solo_atual.pkt --output-pkt r7e_03.pkt --count 3 --evidence artifacts/r7e
python tools/verify_r7e.py --base tests/fixtures/solo_atual.pkt --output-pkt r7e_30.pkt --count 30 --evidence artifacts/r7e
python tools/run_regression.py
```

Os SVGs, relatórios de compilação, validação, comparação e regressão ficam
em `artifacts/r7e/`. O Sprint 07 e o plugin Subassembly Assistant permanecem
fora desta entrega.

## H01 — retorno da homologação

O usuário informou que abriu um experimental no SAC e no Civil 3D. No ensaio
com EG, a consulta a 2 m e o início do embutimento funcionaram. A feature line
do início do embutimento não foi gerada. Ao usar PerfilEmbutimento, a
quantidade de degraus fez o escalonamento ultrapassar a extensão esperada.
A mensagem não identificou o hash do exemplar, a versão Autodesk ou os
parâmetros da estação exibida.

A H01 mantém o Mark Point único em P72 e inclui o código de ponto literal
`InicioEmbutimento` em P72 para o corredor. O link L671 continua com código
`Top`. P500 mantém apenas `[CodigoP99]`. O código novo acompanha P72 nas
estações do ramo EG que emitem esse ponto.

No modo PerfilEmbutimento, as 29 decisões após o primeiro degrau passam a
respeitar `NumeroBlocos`. Os blocos inteiros cobrem a altura até o perfil.
A parte do último bloco inteiro que já está abaixo da cota do perfil conta
para o embutimento. Somente o saldo é complementado em meias alturas, com
avanço a cada par, mantido o teto existente de 30 etapas principais. Isso
preserva as alturas inteiras e de meio bloco. Entre cotas de assentamento o
perfil pode cruzar dentro de um bloco. A execução fora do modo de perfil
mantém as expressões originais como ramo alternativo.

| Altura até perfil | Altura de bloco | Inteiros | Meios adicionais |
|---:|---:|---:|---:|
| 5,10 m | 1,00 m | 6 | 0 |
| 5,90 m | 1,00 m | 6 | 1 |
| 5,00 m | 1,00 m | 5 | 1 |
| 6,00 m | 1,50 m | 4 | 1 |

As especificações H01 recompilam a partir dos mesmos
modelos nativos. Os PKTs, diagnósticos e comparações ficam em
`artifacts/r7e_h01/`. O reteste funcional da H01 está pendente.

| H01 | SHA-256 |
|---|---|
| 03 | `649184138a4d454caac3b56a2623b249559a70d9bc3833fd0110eac39f656ba6` |
| 30 | `d76f09c2a0df49e3354fbfe4101470db53f88670bff14566ef15e303c780bcef` |

As duas H01 passaram na validação aprofundada com os mesmos totais de
diagnósticos da r7e anterior. A comparação confirmou apenas o XAML alterado,
as mesmas arestas e posições do Flowchart e as expressões anteriores nas
alternativas das 90 alterações condicionais de perfil. Passaram 65 testes
unitários e 14 integrações. Duas integrações dependentes dos fixtures
históricos continuam pendentes.

## H02 — plataforma quando o perfil tem prioridade

Novo retorno do usuário: a H01 reconheceu o target, mas a plataforma na
superfície e a feature line InicioEmbutimento continuaram ausentes. O fluxo
da H01 encaminhava PerfilEmbutimento diretamente à contagem de blocos. A
sequência que constrói P500 e habilita P72 ficava exclusiva do ramo EG.

Na H02, um perfil válido mantém a cota do início e a contagem da H01. Quando
há amostra válida de EG no afastamento da face do degrau, o fluxo reutiliza
a sequência existente da plataforma:

- P72 fica na face e na cota de PerfilEmbutimento. O Point Code e o Mark
  Point único continuam sendo InicioEmbutimento.
- P500 fica sobre EG, à distância horizontal DistanciaPlataforma da face.
  A plataforma pode ter inclinação quando as cotas do perfil e da EG
  diferem. P500 mantém CodigoP99 e o link L671 mantém o código Top.
- Sem amostra de EG, o fluxo mantém o muro definido pelo perfil e segue
  sem emitir a plataforma desse ramo. A busca e a plataforma originais do
  modo EG sem perfil mantêm seu comportamento.

O compilador ganhou a opção genérica success_via, que reaproveita uma etapa
nativa em linha no caminho de sucesso. A movimentação conserva os nomes e
os vínculos do grafo sem acrescentar referências adiantadas. As
especificações H02 partem da base original fixada pelo mesmo SHA-256.
Os arquivos e as evidências de verificação ficam em artifacts/r7e_h02.
Os dois PKTs H02 ainda precisam de reteste funcional no SAC e Civil 3D.

| H02 | SHA-256 |
|---|---|
| 03 | `a4c85543b82704a6d7b24b5cf34ce907011eeb81bf4b9af83050e4240e9fc522` |
| 30 | `58fdf4bee2cc303ad4ac3c1f6899c72d4981d724dbae1c1c3141d0a33dd434d9` |

Os dois PKTs passaram na validação aprofundada. A comparação com a H01
confirmou os vínculos acima, o XAML como único membro alterado e o layout
sem conflitos. Há um aviso estático adicional sobre AP901 na expressão
condicional de P72. A referência só é avaliada no ramo em que o perfil
fornece AP901. A regressão passou com 67 testes unitários e 14 integrações,
com duas integrações pendentes pelos fixtures históricos.

## H03 — plataforma horizontal no modo perfil

O usuário confirmou que a feature line InicioEmbutimento passou a ser gerada
nos dois casos da H02. Pediu que a plataforma no modo PerfilEmbutimento
permaneça horizontal, mesmo quando a largura difere de 2 m. A regra de
afastamento por DistanciaPlataforma continua aplicável ao modo governado
pela EG, com o valor padrão de 2 m. O retorno não veio associado ao hash
de um PKT individual ou ao build Autodesk.

No modo perfil, o modelo nativo SlopeToSurface consulta EG a 0% a partir da
face, na cota de PerfilEmbutimento. O fluxo exige um encontro no sentido
externo e uma largura positiva. P500 e P72 são emitidos à mesma cota e usam
a largura encontrada. Sem encontro válido, o muro mantém o perfil e a
plataforma fica ausente naquele trecho. O Point Code InicioEmbutimento
continua em P72, CodigoP99 em P500 e Top no link da plataforma.

A especificação H03 de 30 consultas
mantém a busca EG da H02. O artefato e as evidências estão em
`artifacts/r7e_h03/`. A H03 aguarda reteste Autodesk.

O PKT H03 tem SHA-256
`089cf35157315c0750915ad25aea280dae9c131904d3e2cf9d809d592eccdd58`.
A comparação com a H02 confirmou o mesmo grafo, a busca EG preservada
e o layout sem conflitos. A validação aprofundada passou com avisos
de disponibilidade estática e reutilização de IDs herdados. Passaram
67 testes unitários e 14 integrações, com duas integrações pendentes
pelos fixtures históricos.

## H04 — contingência da plataforma no modo perfil

O usuário relatou ausência da plataforma e de InicioEmbutimento no modo
perfil da H03. Nessa versão, ambos dependiam do retorno da interseção
horizontal nativa com EG. O relato de campo não identifica se a ausência
decorreu da superfície na estação ou do resultado da operação no Autodesk.

Na H04, o primeiro caminho tenta o encontro horizontal externo com EG.
Se a busca não retornar um encontro válido ou EG estiver indisponível,
um perfil válido dentro do alcance do muro e com largura positiva usa
DistanciaPlataforma como largura de contingência. A plataforma permanece
na cota do perfil e P72 emite o Point Code InicioEmbutimento. A extremidade
desse caminho fica na cota do perfil, sem ajuste vertical à superfície.
A busca do modo somente EG mantém o afastamento de projeto, padrão 2 m.

A especificação H04 preserva a base e os
modelos nativos da H03. A H04 ainda precisa de ensaio funcional no Civil 3D.

O PKT H04 tem SHA-256 `e89d2d052999f086bcd7286350bb552b4cf6620ac2d5857b910d08cb3e912ad1`.
A validação aprofundada passou com avisos estáticos. O grafo confirma
a convergência da busca EG e da contingência do perfil na mesma atividade
de plataforma e no único Mark Point em P72. O layout ficou sem conflitos.
Passaram 68 testes unitários e 14 integrações. Duas integrações ainda
dependem do manifesto histórico.

## H05 — término da plataforma no encontro com EG

No Civil 3D, o usuário observou que a plataforma da H04 avançou além da EG
no modo perfil. A H05 retira a largura de contingência nesse modo. Um perfil
válido dentro do alcance do muro posiciona P72 na face, na cota do perfil,
e aciona o único Mark Point InicioEmbutimento. P72 também mantém o Point
Code que o corredor usa para gerar a feature line.

A consulta nativa `CreateAuxPoint.SlopeToSurface` a 0% continua fornecendo
a largura até um encontro válido no lado externo. P500 e L671 são emitidos
apenas quando há esse encontro. O P500 usa o modelo nativo de ponto
com link automático e recebe `[CodigoP99]`. Nos modelos locais inspecionados,
a serialização de `SlopeToSurface` estava disponível para o ponto auxiliar,
por isso a consulta ficou separada da emissão de P500. O ramo governado
apenas pela EG conserva o afastamento `DistanciaPlataforma`, padrão 2 m.

A especificação H05 é gerada sobre a
base de hash confirmado. O reteste Autodesk está documentado na
[matriz de cenários](docs/R7E_AUTODESK_SCENARIOS.md#reteste-h05).

O PKT H05 está em `artifacts/r7e_h05/`. SHA-256
`a635fcecbbdbc9a1e31d1f87092640068d1159efefad7782ee487a1ab58d4fe9`.
Duas compilações produziram PKTs idênticos. A validação aprofundada foi
aprovada com a mesma contagem de avisos da H04: 100 de disponibilidade por
caminho e um de reutilização de identificador geométrico. Passaram 69
testes unitários e 14 de integração. Dois testes históricos dependem do
manifesto local.
O Flowchart organizado está em `artifacts/r7e_h05/flowchart.svg`.
A comparação estrutural confirmou layout idempotente e sem conflitos,
a busca EG inalterada e a passagem pelo P72 com ou sem encontro no
modo perfil. Entre os membros internos, somente o XAML mudou.

## H06 — busca horizontal nos dois sentidos nativos

O usuário reportou que a H05 continuou sem criar a plataforma numa seção
com encontro aparente com EG. A imagem registra o sintoma. O retorno da
atividade nativa e o motivo da rejeição naquela estação seguem sem
confirmação.

A especificação H06 consulta a EG a
0% nos dois modos de `ReverseSlopeDirection3`. A diferença em X entre a
face e um ponto auxiliar criado com Delta X positivo dá a referência do
sentido externo, inclusive em uma seção espelhada. O fluxo aceita
somente candidatos válidos nesse sentido e escolhe o mais próximo se
ambos forem aceitos. P72 e InicioEmbutimento continuam independentes
da consulta. O ramo somente EG mantém a busca dos 30 degraus e sua
largura de projeto. A H06 requer reteste na estação reportada.

PKT H06 em `artifacts/r7e_h06/`. SHA-256
`a78d94324e184e82c3392262e5a0aa482cfb104b3ffcf19c4be918906d933bde`.
A validação aprofundada passou com a mesma contagem de avisos da H05.
O Flowchart ficou sem conflitos e o caminho sem encontro continua
chegando ao Mark Point em P72. Somente o membro XAML mudou.
Passaram 69 testes unitários e 14 de integração, com dois ensaios
históricos pulados por falta do manifesto local.

## H07 — embutimento com target somente EG

O usuário confirmou que a plataforma com target de elevação funcionou na
H06 e reportou perda do embutimento ao voltar ao modo somente EG.
A busca nova preenchia R7eDegrau e a cota da interseção. As decisões que
dimensionavam a face continuavam dependendo dos AP902–AP931 da busca antiga.

A H07 aplica, quando há um degrau EG
selecionado, as mesmas regras de contagem usadas no modo perfil. A cota
de P72 é a referência, com mínimo de 0,40 m ou 10% da altura útil,
desconto da parte enterrada do último bloco inteiro e complemento por
meias alturas. A busca, a largura da plataforma e o caminho de altura
fixa foram preservados. O limite existente de 30 blocos total pode
restringir o embutimento próximo da altura máxima.

PKT H07 em `artifacts/r7e_h07/`. SHA-256
`0b74b5abf0277591757fc016d49ed2ebc7a097837161549068a9e6c11d386214`.
A validação aprofundada passou com a mesma contagem de avisos da H06
e layout sem conflitos. Passaram 70 testes unitários e 14 de integração,
com dois testes históricos pulados por falta do manifesto local.
Os casos numéricos de EG verificaram o mínimo e o complemento por
meias alturas nos dois lados.

Em 26/11/2026, o usuário confirmou no Civil 3D que o embutimento no modo
somente EG da H07 funcionou corretamente e que a comparação entre as duas
superfícies definiu corretamente o talude de escavação. O relato inclui
uma vista do corredor e uma seção. Build Autodesk, parâmetros da estação
e medições do embutimento não foram informados. O registro se aplica aos
cenários relatados. A confirmação da plataforma com target de elevação
permanece registrada na H06.

## H08 — altura fixa no Civil 3D

No reteste da H07, o usuário confirmou a geração da plataforma e da
feature line no modo elevação, a largura de 2 m no modo somente EG e
o funcionamento no SAC. Ao retirar a EG e variar a altura fixa, o muro
permaneceu com 30 m. Build Autodesk e operações específicas no SAC não
foram discriminados.

Na H08, o fallback usa `P1.Y - AlturaMuro`
como cota de referência. As decisões executam a quantidade calculada de
blocos em todos os modos, com as regras de blocos inteiros e de meia altura
usadas na H07 com target. A saída mantém o limite de 30 blocos. A busca EG
e a plataforma do modo elevação conservam as operações da H07.

PKT H08 em `artifacts/r7e_h08/`. SHA-256
`ae51acb607037bde76ec1ad11cba6df93e779ae8b253792150221626aef65dc7`.
A validação aprofundada passou com a mesma contagem de avisos da H07.
A comparação confirmou as 29 decisões de continuidade por NumeroBlocos,
a ligação do fallback ao cálculo da cota e o Flowchart sem conflitos.
Passaram 71 testes unitários e 14 de integração. Dois testes históricos
foram pulados por falta do manifesto local. O comportamento da H08
aguarda reteste no Civil 3D.

## H09 — início do embutimento em altura fixa

O usuário confirmou que a altura fixa da H08 ficou correta e pediu a
identificação do início do embutimento também nesse modo, mesmo sem
plataforma horizontal.

Na H09, P72 e seu único Mark Point
foram movidos para o trecho Roadway comum aos três modos, depois do cálculo
de CotaInicioEmbutimento e da contagem dos blocos. O P72 recebe o Point
Code InicioEmbutimento. Na altura fixa, a cota é P1.Y − AlturaMuro e a
posição na face segue o número de blocos inteiros calculado. O ramo que
cria P500 e a plataforma continua condicionado ao resultado dos targets.

PKT H09 em `artifacts/r7e_h09/`. SHA-256
`f99fef466332a428f7f3c6b82b1458794a878780640d158de5b2d5d341e05d20`.
A validação aprofundada passou. A comparação confirmou a convergência
da altura fixa e dos targets antes de P72, a ordem de criação do ponto
e do Mark Point, e o layout sem conflitos. Passaram 71 testes unitários
e 14 de integração. Dois testes históricos foram pulados por falta
do manifesto local. O usuário confirmou a geração de InicioEmbutimento
em altura fixa no Civil 3D.

## Fechamento dos Sprints 05 e 06

Encerrados em 26/11/2026 com a aprovação computacional do PKT Engine
v0.6.0 e o aceite da aplicação real r7e no escopo ensaiado.

| Revisão | Confirmação funcional informada pelo usuário |
| --- | --- |
| H07 | SAC operacional. No Civil 3D, plataforma e feature line no modo elevação, largura de 2 m e embutimento com somente EG e comparação das duas superfícies para o talude de escavação. |
| H08 | Altura fixa correta no Civil 3D. |
| H09 | Geração de InicioEmbutimento na altura fixa no Civil 3D. |

A H09 é o artefato de encerramento. Seu hash e sua validação estrutural
constam acima. A [matriz de ensaios](docs/R7E_AUTODESK_SCENARIOS.md)
mantém cada confirmação associada à revisão ensaiada. Os builds Autodesk,
a verificação próxima ao limite de 30 blocos e os dois testes históricos
dependentes do manifesto local seguem sem confirmação. A integração ao
Subassembly Assistant permanece no escopo futuro do Sprint 07.
