# PKT Engine — relatório de entrega do Sprint 01

Data: 2026-11-25. Versão: 0.1.0.

**Resultado:** motor Python independente implementado no escopo estrutural do
Sprint 01. **35 testes passaram**, sem falhas ou skips na execução final.
Três round-trips preservaram todos os membros internos byte a byte. Os hashes
dos arquivos originais e das cópias de teste foram conferidos e permaneceram iguais.
Não foi realizado teste funcional em aplicativo Autodesk.

## Entregáveis

| Item solicitado | Entrega |
|---|---|
| Estrutura modular | `src/pkt_engine`: package, xml_index, editing, inventory, validation, comparison, cli, errors |
| Leitura e extração | Snapshot ZIP limitado, CRC, nomes/caminhos verificados, extração para diretório novo |
| Inventário | Parâmetros, targets, variáveis, atividades, pontos, links/autolinks, shapes e Flowcharts |
| IDs/referências/layout | QName, caminho ordinal, linha, namespaces, referências explícitas e apresentação |
| Edição controlada | Patches em valores existentes, precondições e pós-condições, sem reserialização global |
| Reempacotamento | Demais membros preservados; verificação antes da publicação; sem sobrescrita |
| Validação inicial | XML/ZIP, referências explícitas ausentes, IDs/declarações, prefixos e algumas arestas de fluxo |
| CLI | `inspect`, `validate`, `compare`, `repack`; launcher `pkt.py` e entrada de pacote |
| Testes/documentação | 35 testes; sete documentos solicitados; evidências reproduzíveis |

Geração neste sprint significa gerar um novo PKT a partir de um pacote existente.
Não foi implementada geração arbitrária de atividades, nem uma biblioteca de
serializações nativas inventadas. As regras de engenharia permanecem fora do motor.

## Critérios de aceite e evidências

| Critério | Resultado observado |
|---|---|
| Reempacotamento sem alterar conteúdo interno | Aprovado para os três exemplares; `*.compare.json`: `identical_content=true` |
| Preservar namespaces e referências XAML | Bytes XAML idênticos nos round-trips; patches mínimos preservam o restante; testes de bindings e prefixos |
| Identificar referências inexistentes/inconsistências | Testes negativos para x:Reference, pontos/links, Assembly, duplicatas e XML inválido passaram |
| Comparar versões de um mesmo PKT | Demonstração de rótulo no solo atual produz exatamente uma diferença de atributo no XAML |
| Exemplos de barragem e solo reforçado | Barragem confirmada do plugin, SoloReforçado V04 e última base fornecida pelo usuário |
| Preservar originais | SHA-256 anterior/posterior igual nos três caminhos de origem |

Os checks não esgotam todas as inconsistências possíveis do formato. O significado
de `valid=true` é limitado às regras documentadas em `validation.py` e
KNOWN_ISSUES.md. Não significa compatibilidade funcional SAC/Civil 3D.

## Exemplares e inventário

| Cópia de teste | Parâmetros¹ | Targets | Variáveis | Pontos² | Links² | Shapes | Flowcharts |
|---|---:|---:|---:|---:|---:|---:|---:|
| barragem.pkt | 60 | 4 | 292 | 431 | 474 | 121 | 1 |
| solo_v04.pkt | 25 | 6 | 20 | 21 | 16 | 0 | 3 |
| solo_atual.pkt | 17 | 3 | 60 | 173 | 134 | 0 | 1 |

¹ Inclui declarações de infraestrutura em x:Members; targets são subconjunto.
² Ocorrências estáticas, incluindo pontos auxiliares/interseções, saídas de
StripSurfaceActivity e autolinks. Não são quantidades executadas numa seção.

O solo atual contém 138 CreatePoint, 5 CreateAuxPoint e 30 AuxIntersection.
Seus 134 links inventariados são autolinks; não há CreateLink explícito.
O catálogo reúne **16 tipos de atividade/controle observados**, com propriedades,
combinações de argumentos, namespaces e proveniência. Não é um esquema SAC exaustivo.

## Estados de validação separados

| Artefato | Estrutural | Abertura no SAC | Funcionamento no Civil 3D |
|---|---|---|---|
| Barragem e round-trip | Aprovada com avisos | Não testado nesta entrega | Não testado nesta entrega |
| Solo V04 e round-trip | Aprovada com avisos | Não testado | Não testado |
| Solo atual e round-trip | Aprovada com avisos | Não testado | Não testado |
| Solo atual edit-demo | Aprovada com avisos | Não testado | Não testado |

Os avisos são `GEOMETRY_ID_REUSED`, agrupados por classe: três na barragem,
dois no V04 e um no solo atual. As ocorrências e seus localizadores constam
nos relatórios completos. Repetição pode ocorrer em ramos alternativos;
esta versão não prova a exclusividade dos caminhos.

A confirmação histórica da barragem pelo usuário está registrada no plugin;
ela não foi transferida para as saídas do motor. Nenhuma geometria foi revisada
para a r7e. A única edição demonstrativa mantida na entrega acrescenta
`(Sprint01 TESTE)` a um DisplayName de ponto.

## Originais preservados

| Origem | SHA-256 antes e depois |
|---|---|
| Barragem_Terra_v0_5_5_NAMaxMontante_CORRIGIDO.pkt, plugin 0.1.11 | `d3ddd43f47ec7ca1190c17eb46dc88f248fe07968a97fecfe10a3aa79628c02f` |
| SoloReforçado_V04.pkt, plugin 0.1.11 | `ce8bf1c0d3de199d058a6bd324ee72720572ff8db5deafdd23325cec4cfb527e` |
| SoloReforcado_Aterro.pkt, fornecido pelo usuário | `48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1` |

Caminhos completos: `tests/fixtures/manifest.json`. O arquivo fornecido está em
`C:/Users/icaro.alves/OneDrive - SONDOTECNICA/SAC/SoloReforcado_Aterro.pkt`.

## Execução e revisão

Ambiente: Windows 11, Python 3.14.5. Biblioteca padrão, sem execução de DLLs.

```text
py -m unittest discover -v
Ran 35 tests in 10.318s
OK

py tools/verify_delivery.py --output artifacts/sprint01 --check-originals
passed: true; packages: 3; catalog_activities: 16

py pkt.py --help
exit code: 0; quatro comandos disponíveis
```

A saída completa da suíte está em `artifacts/sprint01/test-results.txt`.
Foram exercitados os quatro comandos em subprocessos, inclusive códigos de
retorno, patch de propriedade real, recusa de sobrescrita e referências quebradas.
O gerador de evidências também é exercitado pela suíte. A instalação opcional pip
não foi executada; launcher e execução por módulo foram verificados.

Houve falhas esperadas durante desenvolvimento antes das implementações/correções,
além de bloqueio ambiental de temporários no sandbox. Os testes finais foram
executados com autorização fora do sandbox e não deixaram falhas pendentes.

A revisão independente encontrou quatro defeitos: encoding com espaços,
comparação de bindings de namespace, falso erro em If.True e proteção incompleta
de identificadores. Foram reproduzidos e corrigidos com testes de regressão.
Também foi verificado que o relatório da CLI após repack usa o hash da saída.
Não ficou achado crítico/importante da revisão adiado.

## Arquivos de evidência

- `artifacts/sprint01/summary.json`: resumo verificável.
- `artifacts/sprint01/*.inspect.json`: inventários completos.
- `artifacts/sprint01/*.validate.json`: diagnósticos com localização.
- `artifacts/sprint01/*.compare.json`: igualdade interna e edição demonstrativa.
- `artifacts/sprint01/*.roundtrip.pkt`: cópias reempacotadas.
- `artifacts/sprint01/solo_atual.edit-demo.pkt`: exemplo somente de rótulo.
- `artifacts/sprint01/edit-demo.patch.json`: plano usado na demonstração.
- `SAC_ACTIVITY_CATALOG.json`: catálogo observado, idêntico à cópia nas evidências.

## Decisões e limitações materiais

- Workspace atual reutilizado, sem inicializar Git; plano e registro permanecem
  no projeto porque não há histórico Git para recuperá-los.
- Runtime sem dependências externas; Python >=3.11 declarado, apenas 3.14.5 testado.
  A matriz de versões/sistemas permanece pendente.
- Edição somente UTF-8, sem IDs/namespaces e sem criação de nós; custo: outras
  codificações e alterações estruturais precisam de implementação futura específica.
- Reutilização de IDs geométricos tratada como aviso; custo: possíveis conflitos
  de execução continuam dependentes de análise por caminho e teste Autodesk.
- Publicação de PKT por hard link sem sobrescrita; custo: filesystem sem suporte
  é recusado. Extração não é atômica, mas usa diretório novo e limpeza em falha.
- Sem avaliação VB, tipagem completa, sincronização automática de metadados/DLLs,
  validação de fechamento de shapes ou garantia de disponibilidade por ramo.
- A base fornecida é registrada como a mais recente; a designação r7e não foi
  inferida do nome genérico. A próxima etapa deve vincular a revisão ao hash e
  definir patches/edições concretos, conforme ROADMAP.md.

O escopo computacional do Sprint 01 está entregue. A homologação Autodesk e a
revisão geométrica/Flowchart r7e permanecem etapas posteriores, explicitamente
separadas desta validação estrutural.
