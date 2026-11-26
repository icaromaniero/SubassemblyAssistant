# Roadmap

## Sprint 01 — entregue no escopo estrutural

Leitura/extração, inventário, índice XML, patches em valores existentes,
reempacotamento, comparação, validação inicial, CLI, testes e evidências.
Nenhuma certificação funcional Autodesk.

## Sprint 02 — atividades nativas com proveniência (parcial experimental)

Implementados extrator lexical, clonagem com IDs atribuídos, inserção em Sequence,
descritores Flowchart somente leitura e exemplos locais. CreateAuxLink e edição
de grafo dependem de exemplar/etapa futura; homologação Autodesk pendente.

- Recolher exemplares mínimos salvos pelo SAC 2026 para cada atividade suportada.
- Evoluir o catálogo observado para contratos versionados de argumentos, tipos,
  Positioning, propriedades visuais e namespaces; manter desconhecidos explícitos.
- Acrescentar suporte por atividade por meio de adaptadores, sem regras de engenharia
  no parser ou no serializador. Cada serialização nova exige exemplar e teste.
- Expandir relações ATC/EMD/PVD/XAML e validar sincronização de parâmetros.
- Exercitar matriz Python e ampliar testes com outros PKTs do catálogo do plugin.

## Sprint 03 — edição de Flowcharts

Entregues experimentalmente: leitura e reconexão de grafo, inserção de
FlowSteps e decisões, clonagem de regiões inline e análise estática de
disponibilidade. Os três PKTs e a cobertura constam no relatório do Sprint 03.
Continuam pendentes a validação visual, a homologação Autodesk e a ampliação
dos formatos de aresta e de subgrafo suportados.

- Modelo de grafo separado da representação lexical XAML, com mapeamento reversível.
- Resolução de escopos e referências, alocação de IDs e preservação de layout.
- Operações transacionais de conexão/inserção baseadas em fragmentos SAC reais.
- Verificações de alcançabilidade e disponibilidade de variáveis/pontos por caminho.
- Teste obrigatório de salvar/reabrir e preview no SAC antes de alegar suporte.

## Sprint 04 — organização visual de Flowcharts

Organizador hierárquico com roteamento ortogonal e modo localizado, disponível
na CLI. Três PKTs organizados e um caso sintético de 30 decisões têm evidência
de preservação do workflow e idempotência. Consultar o relatório do Sprint 04
para a matriz de formatos, componentes compilados e limitações.

Pendências: homologar os PKTs no SAC e no Civil 3D, conferir a sincronização
do compilado após salvar no SAC e auditar as arestas na base exata do Solo
Reforçado quando o fixture estiver disponível.

## Primeiro caso: Solo Reforçado em Aterro r7e

Base atual fornecida: `SoloReforcado_Aterro.pkt`, SHA-256
`48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1`.

1. Vincular a designação r7e à revisão exata e registrar comportamento de referência.
2. Confrontar a estrutura atual com a referência `flowcharts-layout-decisoes-sac.md`;
   não aplicar instruções históricas automaticamente como novas alterações geométricas.
3. Preparar plano explícito para cálculos após convergência, preservando inicialmente
   fórmulas, targets e layout. Nenhuma mudança desse tipo foi feita neste sprint.
4. Executar testes estruturais e comparação controlada, depois abrir/salvar/reabrir
   no SAC. Registrar preview separadamente do comportamento no Civil 3D.
5. Ensaiar targets válidos/ausentes, fallback, Layout/Roadway, seção invertida e
   limites de blocos conforme requisitos aprovados do projeto.

## Integração futura com Subassembly Assistant

Usar API Python ou CLI JSON versionada. Camada do plugin escolhe exemplos e regras
de engenharia; o motor processa arquivos e retorna diagnósticos. Execução Autodesk
e suas evidências ficam em adaptador separado, nunca inferidas de ZIP/XML válido.
