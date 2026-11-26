# PKT Engine — arquitetura do Sprint 01

Estado: arquitetura aprovada e implementada; evidências em artifacts/sprint01.
Data: 2026-11-25. Alvo: pacotes do Autodesk Subassembly Composer 2026.

## Objetivo e limites

Motor Python independente para ler, extrair, inventariar, comparar, editar
propriedades existentes e reempacotar PKTs. Nenhuma regra de dimensionamento
pertencerá ao núcleo. Geração neste sprint significa produzir um pacote derivado
de um exemplar real; criação de atividades e Flowcharts fica para etapas futuras.
Não executar DLLs, expressões ou qualquer conteúdo dos pacotes.

## Abordagens

Abordagem aprovada: leitura XML sem execução, com índice de posições
no documento original e patches restritos a valores existentes. Preserva os
bytes fora dos intervalos alterados. Rejeitar edições quando o intervalo não
puder ser identificado sem ambiguidade.

Alternativa: reserializar uma árvore XML. Facilita mudanças estruturais, mas
pode alterar namespaces e apresentação; a referência do plugin registra falha
no Workflow Designer após reserialização. Não recomendada neste sprint.
Substituição textual global também não atende à seleção estrutural exigida.

## Módulos e contratos implementados

- `package`: leitura ZIP, limites de tamanho, rejeição de caminhos inseguros,
  entradas duplicadas e links simbólicos; extração para destino novo.
  Preservar bytes, ordem, comentário e metadados de membros quando suportados.
- `xml_index`: parsing seguro, nomes qualificados, escopos de namespaces,
  hierarquia, endereços de elementos e intervalos dos valores no original.
- `inventory`: parâmetros, targets, variáveis, atividades, pontos, links,
  shapes, Flowcharts, identificadores, referências e metadados visuais.
  Registrar membro e endereço estrutural em cada ocorrência. Distinguir
  propriedades XML de instâncias de atividades. Não confundir contagem estática
  com geometria executada, nem ignorar autolinks de pontos.
- `editing`: plano de patches com membro, seletor inequívoco, propriedade,
  valor anterior esperado e novo valor. Permitir apenas propriedades existentes;
  escapar valores XML, validar o resultado e rejeitar patches sobrepostos.
  Não renomear automaticamente símbolos nem alterar IDs ou namespaces.
- `validation`: diagnósticos com código, severidade, membro, localização e
  evidência. Verificar ZIP, XML, identificadores e referências explícitas
  observadas nos exemplares, respeitando escopos. Duplicações de PointNumber
  em ramos distintos não serão classificadas automaticamente como erro.
  Não implementar compilador de expressões VB nem garantir tipagem completa.
- `compare`: comparação de nomes e hashes dos membros, seguida de diferenças
  de atributos/textos XML por endereço. Apontar diferenças de serialização
  mesmo quando a estrutura XML for equivalente.
- `cli`: `inspect`, `validate`, `compare` e `repack`; saída JSON estável,
  diagnósticos no relatório JSON, erros de operação em stderr e códigos documentados. `repack --patch` recebe um
  plano JSON; sem patch, preservar o conteúdo descomprimido integralmente.

API pública sem dependência do plugin e sem regras específicas da barragem ou
solo reforçado. Biblioteca padrão e Python 3.11+ declarado, testado em 3.14.5.
Estrutura: `src/pkt_engine`, `tests`,
`tests/fixtures`, `docs` e `pyproject.toml`.

## Preservação e segurança

Recusar saída existente, saída igual à entrada e aliases do mesmo arquivo.
Preparar PKTs em temporário e publicar por hard link somente após verificação.
Extrair apenas para diretório novo, com todos os caminhos previamente validados;
limpar a saída criada pela operação se houver falha de I/O. Extração não é atômica.
Impor limites de quantidade de entradas, tamanho descomprimido e razão de
compressão; rejeitar DTD e entidades externas. Não modificar os exemplos do
plugin. Registrar SHA-256 de origem e conferir ao fim dos testes.

O contrato de round-trip exige igualdade byte a byte de cada membro interno;
não exige ZIP externo idêntico, pois recompressão e cabeçalhos podem diferir.
Conteúdo não editado, incluindo DLLs e imagens, permanece opaco e inalterado.
Uma edição não recompila DLLs nem garante sincronização semântica de metadados.

## Evidências locais já verificadas

Fonte: plugin `subassembly-assistant/0.1.11/skills/subassembly-design`.
Referências lidas: `pkt-workflow.md`, `validacao-e-renomeacao.md` e
`flowcharts-layout-decisoes-sac.md`.

- `examples/confirmados/Barragem_Terra_v0_5_5_NAMaxMontante_CORRIGIDO.pkt`:
  oito membros; XAML de 4.808.184 bytes.
- `examples/SoloReforçado_V04.pkt`: oito membros; XAML de 95.970 bytes.
- Ambos contêm ATC, CFG, XAML, PVD, EMD, CDMD, `[Content_Types].xml` e PNG.
- O usuário forneceu posteriormente `SoloReforcado_Aterro.pkt` como base mais
  recente: sete membros e XAML de 1.528.010 bytes. Sua cópia é `solo_atual.pkt`.
  A designação r7e não foi inferida; V04 permanece somente como regressão histórica.

O catálogo de atividades será extraído dos exemplares com QName, propriedades
e proveniência, distinguindo observação de suporte implementado. Não inventar
serializações nem tratar esse catálogo como especificação exaustiva do SAC.

## Verificação e entrega

Testes automatizados com cópias dos três exemplos: round-trip por membro,
preservação dos originais, inventário, comparação e edição mínima. Casos
negativos: ZIP inválido, XML inválido, referências ausentes, IDs conflitantes
no mesmo escopo, caminhos inseguros, limites de recursos, tentativa de
sobrescrita, seletor ambíguo e precondição de patch divergente.

Documentação final: README.md, ARCHITECTURE.md, ROADMAP.md,
SAC_ACTIVITY_CATALOG.json, KNOWN_ISSUES.md, CHANGELOG.md e
SPRINT01_DELIVERY_REPORT.md. O relatório registrará comandos executados,
resultados, hashes, limitações e pendências.

Estados independentes por artefato: validação estrutural; abertura no SAC;
funcionamento no Civil 3D. Os dois últimos ficam como não testados sem
evidência real no aplicativo. Confirmações históricas dos exemplares não
certificam saídas do motor.

## Continuidade

Biblioteca futura de atividades baseada em exemplares nativos com proveniência;
edição de Flowcharts com gestão explícita de escopos, referências e layout.
Antes de trabalhar na revisão r7e, vincular a designação à base atual fornecida e
registrar seu histórico de validação. Nenhuma alteração geométrica faz parte deste sprint.

## Detalhes dos contratos

`Package.read` lê um snapshot limitado do ZIP em memória e verifica CRC dos membros.
`entries` expõe bytes somente leitura; ZipInfo é preservado internamente.
`repack` aceita substituições explícitas somente de membros existentes; esta é
uma operação de baixo nível, não uma validação SAC. A CLI valida o candidato
antes de publicar patches e recusa candidatos com erros estruturais.

`XmlDocument` usa Expat sem execução de entidades, com callbacks de namespace,
elementos e texto. A tokenização localiza atributos apenas dentro da start-tag
identificada pelo parser. Caminhos ordinais são únicos dentro daquela versão.
Texto misto/CDATA/comentários não são editados. Pós-condições verificam os valores
decodificados. UTF-16 tem um buffer auxiliar para inspeção; offsets são rotulados
como relativos ao buffer auxiliar e sua edição é recusada.

O catálogo é observacional: propriedades, argumentos, namespaces, combinações de
Positioning e localizadores com hash de origem. Não é usado como fábrica de nós.
Adaptadores de atividades e o futuro grafo de Flowcharts deverão consumir o índice
e produzir planos explícitos, mantendo engenharia fora do núcleo.

Integração não depende de tabelas de geometria da barragem ou do solo reforçado.
As regras reconhecidas de declarações/saídas são evidenciadas nos exemplares;
novas atividades não recebem serialização presumida. Limites e ausências de
cobertura constam em KNOWN_ISSUES.md.


## Sprint 04 — organização visual

`flow_layout` lê o grafo do Flowchart e as folhas do dicionário nativo de
apresentação no escopo selecionado. O nível de cada nó é definido pelo maior
caminho que entra nele. A ordenação usa somente o grafo. As dimensões
seriais de cada nó orientam a reserva de espaço.

`layout_geometry` testa interseções de segmentos com caixas e procura
polilinhas ortogonais. Quando os caminhos diretos com até dois cotovelos
estão ocupados, o roteador procura um caminho na grade formada pelas bordas
dos obstáculos. Os conectores longos que convergem podem usar canais externos
distintos. O modo localizado mantém caixas fixas e recalcula apenas as
arestas incidentes à seleção. `editing.patch_xml` aplica as mudanças em
folhas visuais existentes. O empacotador verifica os membros na publicação.


## Sprint 05 — especificações paramétricas

`specification` valida o contrato JSON Schema v1, expande repetições limitadas
e valida o grafo de dependências declarado. `compiler` fixa as fontes por
SHA-256, extrai os modelos nativos e aplica as operações na ordem. Fluxos
progressivos usam o editor e o organizador existentes. A compilação ocorre em
memória e publica somente um PKT estruturalmente válido em destino novo.

`native_declarations` edita as formas de declaração e os espelhos de
parâmetros observados. `parametric_geometry` oferece operações numéricas
reutilizáveis e independentes da serialização. A lógica de referência do Solo
Reforçado reside em `engineering/`, fora de `pkt_engine`. O compilador não
executa expressões SAC nem carrega DLLs.

## Integração adicionada no Sprint 07

O agente escolhe modelos e regras de engenharia e fornece JSON ao
`pkt-assistant`. O adaptador autoriza caminhos e executa a CLI do motor
em subprocesso com timeout, usando o mesmo Python isolado da instalação.
A CLI aplica as operações públicas sobre os membros PKT. As regras
específicas da r7e ficam em `engineering/` e nas suas especificações.
O [contrato do adaptador](docs/PKT_ASSISTANT.md) descreve o executor e
os limites de autorização.
