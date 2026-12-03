# Sprint 05 — compilador paramétrico e situação da r7e

> **Encerrado em 26/11/2026.** A entrega computacional v0.6.0 foi aprovada
> e a aplicação real r7e foi aceita no escopo dos ensaios informados pelo
> usuário. O [relatório da r7e](R7E_DELIVERY_REPORT.md#fechamento-dos-sprints-05-e-06)
> registra os resultados por revisão e as pendências históricas. As seções
> abaixo preservam o estado na data da entrega original.

Atualizado em 26/11/2026. O compilador foi implementado e verificado com
modelos nativos. A aplicação à revisão r7e do Solo Reforçado em Aterro está
bloqueada pela ausência do PKT-base com a revisão e o hash registrados.

## Confirmação recebida do Sprint 04

O usuário aprovou o Sprint 04 e informou que os PKTs experimentais abriram
e funcionaram. A confirmação é geral. A mensagem não especificou versão
Autodesk, aplicativos ou pacotes individuais, nem descreveu salvamento e
reabertura, tarefas de preview, recompilação, condições de target ou casos
do Civil 3D. Os resultados desses ensaios específicos continuam sem registro.
A confirmação se refere aos experimentais anteriores. Os novos PKTs do
Sprint 05 permanecem pendentes de homologação.

## Compilação paramétrica

- O [JSON Schema v1](src/pkt_engine/specification.schema.json) fixa cada
  entrada e fonte de modelos por SHA-256. Os seletores do destino são caminhos
  ordinais no estado imediatamente anterior à operação. Os seletores de
  exemplares referem-se ao PKT nativo original e têm hash de fragmento.
- `repeat` e `repeat_candidates` expandem repetições com índices delimitados.
  O valor `code` gera textos numerados, com preenchimento opcional à
  esquerda. `first_valid` executa a preparação comum antes da primeira
  consulta e a preparação de cada candidato antes de sua condição. Cada
  condição verdadeira segue ao resultado e à junção. A última condição falsa
  segue ao fallback antes da mesma junção.
- `activity` reutiliza a Activity Factory para inserir em uma Sequence.
  `step`, `decision`, `first_valid`, `surface_query` e `intersection`
  reutilizam o editor de Flowcharts. Os modelos observados incluem
  `CreateAuxPoint/DeltaXOnSurface`, `CreateAuxLink` e
  `AuxIntersection/IntersectionLinkPointSlope`. `layout` reutiliza o roteador
  do Sprint 04. A edição usa intervalos de bytes e reaproveita atributos,
  argumentos tipados e formas de conexão nativos.
- `declare` e `set_default` cobrem inputs escalares com espelho ATC conhecido,
  targets com atributo XAML de preview correspondente e variáveis WF em
  coleções existentes. O teste adicional de inicializador String usou o
  `InternalVariableDefine.DefaultValue` nativo e verificou a sincronização
  de `VariableName` e do `OutArgument` tipado. Variantes de parâmetro ou target
  com espelhos não suportados são recusadas.
- A validação inspeciona o PKT-base e o resultado, verifica ciclos e
  dependências declaradas, compara referências tipadas nos grafos editados e
  impede a publicação quando encontra uma referência tipada nova sem
  declaração. Uma definição conhecida cuja disponibilidade não pôde ser
  demonstrada permanece como diagnóstico. A cobertura estática de expressões,
  sequências opacas e símbolos calculados continua delimitada.
- O JSON de compilação contém hashes das entradas e da especificação, origens
  e hashes dos modelos, operações expandidas, membros alterados, diagnósticos,
  DLLs retidas e, na publicação, o hash SHA-256 do PKT final.

## Evidências do motor

Os dois **ensaios genéricos** usam `proCIVIL_2018_1_0_3_SkladbaZdi.pkt` e
`proCIVIL_2018_1_0_1_Trativod.pkt`, com origem e hashes documentados no
[Sprint 03](SPRINT03_DELIVERY_REPORT.md). A geração de 30 consultas foi
executada depois que a versão de três consultas passou estruturalmente. O
ensaio adicional de inicializador String usou
`proCIVIL_2018_1_0_AnalyzaRozdiluVysek.pkt`, SHA-256
`02031b4fdc4ca97d0c8f3ec1508815ff54bc212022bbeff53a77971dd4bf7338`.
As fontes foram obtidas da mesma revisão pública
[pktFragments 4983077](https://github.com/karfous/pktFragments/tree/4983077b9f52b1eb4bae3e315919ca0853cc8ddf).

| PKT em `artifacts/sprint05_delivery/` | Decisões novas / nós totais / arestas | SHA-256 |
|---|---:|---|
| `Ensaio_Parametrico_03.pkt` | 3 / 28 / 33 | `424c870a02b75583e65622ba24f2ce1936fa8d48a6caa2ed69baa85130b421df` |
| `Ensaio_Parametrico_30.pkt` | 30 / 136 / 168 | `75f238df915e606237f953161c375a527f0c3cf5f5d9654298dbe4ed932a07b4` |

Os dois PKTs passaram na validação estrutural com `GEOMETRY_ID_REUSED`,
herdado da base. Os testes verificaram a ordem das ramificações, o caminho de
fallback e a convergência. A análise não encontrou novas referências ausentes
ou de disponibilidade incerta nesses dois grafos. Os layouts ficaram sem
sobreposições ou conflitos de conector e foram idempotentes. As mesmas
especificações geraram PKTs idênticos na repetição. O XAML e o ATC foram os
únicos membros alterados. A DLL foi preservada byte a byte. A recompilação,
abertura, preview e execução dos dois novos PKTs ainda não foram ensaiados.

**Regressão.** Passaram 53 testes unitários e sete integrações, incluindo as
três com os PKTs do Sprint 03 e quatro com fontes nativas do Sprint 05.
Oito integrações ficaram explicitamente puladas pela ausência do manifesto
e dos fixtures originais, entre eles `solo_atual.pkt`. A regeneração
dos artefatos dos Sprints 03 e 04 foi comparada byte a byte com as entregas
anteriores e produziu os mesmos arquivos.

## Aplicação r7e

- **Base requerida.** `SoloReforcado_Aterro.pkt` (cópia documentada
  `tests/fixtures/solo_atual.pkt`), SHA-256
  `48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1`.
  O hash foi pesquisado nos PKTs locais disponíveis e não houve correspondência.
  O checkout e as áreas de arquivos anexos não continham a base original ou o
  manifesto. Nenhum PKT r7e de 3 ou 30 degraus foi gerado.
- **Referência numérica.** `engineering/solo_reforcado_r7e.py` verifica a
  busca de cima para baixo em até 30 faces dadas previamente. Consulta a
  superfície na distância horizontal indicada, com padrão 2 m e sentido
  explícito. Verifica o segmento vertical e termina no primeiro resultado.
  Para um acerto, calcula a posição de P500 na extremidade da plataforma e
  P72 na face. Retorna a altura fixa no fallback. O cálculo do piso de
  embutimento é `max(0.40, 0.10 * altura_util)`. Foram testados inclinações
  de ambos os sinais, sentidos espelhados, limite do segmento, alvo ausente
  ou sem resultado, último acerto em 30 e altura no limiar de 4 m.
- **Auditoria pendente.** O utilitário `tools/audit_solo_r7e.py` confere
  o hash antes de listar formas de arestas e âncoras explícitas. A base
  é necessária para identificar a posição da busca em Layout/Roadway, a
  prioridade real dos targets, as faces independentes da altura final,
  os escopos de `CodigoP99` e a posição de um único Mark Point
  `InicioEmbutimento`, além das dependências de P501, `BaseMuro` e regras
  dos blocos. A referência numérica não altera esses componentes.
- **Sequência de entrega real.** Com a base conferida, auditar os caminhos,
  reutilizar os modelos nativos compatíveis, publicar o experimental de
  três degraus e validar sua estrutura antes da expansão para 30. A
  integração definitiva ao plugin permanece pendente.

## Reprodução

Com as dependências do projeto instaladas e os dois modelos de geração em
`tests/fixtures/sprint05_models/`:

```sh
PYTHONPATH=src python -m unittest discover -s tests -t . -v
PYTHONPATH=src python -m unittest discover -s tests/integration -v
python tools/sprint05_examples.py --base tests/fixtures/sprint05_models/SkladbaZdi.pkt --models tests/fixtures/sprint05_models/Trativod.pkt --output artifacts/sprint05_nova
python pkt.py validate-spec artifacts/sprint05_delivery/Ensaio_Parametrico_03.json --check-sources
python pkt.py generate artifacts/sprint05_delivery/Ensaio_Parametrico_30.json compilado.pkt
python tools/audit_solo_r7e.py tests/fixtures/solo_atual.pkt
```

`validate-spec` sem `--check-sources` verifica a especificação sem precisar
dos PKTs. O argumento opcional compila em memória e verifica os artefatos
de entrada. `generate` exige destino novo. O utilitário de auditoria exige
o PKT original com o hash indicado.
