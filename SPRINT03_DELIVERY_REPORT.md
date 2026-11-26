# Sprint 03 — relatório de progresso técnico

Atualizado em 26/11/2026. O Sprint 03 permanece aberto para homologação Autodesk
e ampliação dos formatos de edição suportados. A base do motor é `a78a0d0`.

| Etapa | Resultado | Commit |
|---|---|---|
| 03A | Inserção entre dois nós via `FlowStep.Next` ou outra aresta explícita com exemplar correspondente. Aloca nomes XAML e IDs de atividade/geometria, ajusta conector e registra o nó no Flowchart. | `1cd8304` |
| 03B | Inserção de `FlowDecision` com dois ramos distintos e convergência no destino original. Ajusta `TrueConnector`, `FalseConnector` e os conectores dos novos passos. | `dbd9b89` |
| 03C | Clonagem lexical de região contígua com entrada única e junção comum. Remapeia nomes XAML, ActivityId, IDs geométricos e variáveis internas nos formatos reconhecidos. Analisa disponibilidade por caminho e gera o piloto progressivo. | `63226d7` |

## Evidência nativa

O checkout contém o catálogo histórico e o roadmap, mas não os PKTs locais
ignorados pelo Git nem um documento separado com os critérios de aceite. A
avaliação abaixo usa o roadmap e os critérios da solicitação de continuação.
Os exemplos públicos usados nesta execução vêm de
[pktFragments, revisão 4983077](https://github.com/karfous/pktFragments/tree/4983077b9f52b1eb4bae3e315919ca0853cc8ddf).

- Base `proCIVIL_2018_1_0_3_SkladbaZdi.pkt`,
  SHA-256 `841b2d69d59a056ce31fba54893f6f3b9b2ad4adbc44e91cfaec8330d9b0773d`.
  No Flowchart `/0/3`, o XAML mostra `FlowStep.Next` inline, `FlowDecision.True` e
  `FlowDecision.False`, convergência por `x:Reference` e referências diretamente
  no Flowchart para registrar os nós. Mostra também `ShapeLocation`, `ShapeSize`,
  `ConnectorLocation`, `TrueConnector` e `FalseConnector`.
- O catálogo já registrava `CreateAuxLink` com `LinkNumber=ALn` em
  `Sobrealtura.pkt` e `Acostamento_Ombro_LD_4_Camadas_R21 5.pkt`. Para recuperar
  os bytes de um modelo com esse contrato, foi usado o primeiro `CreateAuxLink`
  nativo de `proCIVIL_2018_1_0_1_Trativod.pkt`, SHA-256
  `1480622f2a39a1fb07c83338bd475ab2f65fb9ebae37ba19462ba6b0a04a910c`.
  O fragmento contém `StartPoint`, `EndPoint`, `ActivityId` e `LinkNumber=AL1`.
  O gerador aceita um dos PKTs catalogados como fonte alternativa, se disponível
  e se o elemento tiver as propriedades e os namespaces compatíveis.

## PKTs gerados

Arquivos em `artifacts/sprint03_delivery/`. O `summary.json` registra membro,
caminho do modelo de link, hashes completos e diagnósticos por pacote.

| Arquivo | Nós / arestas | Estrutural | SAC | Civil 3D |
|---|---:|---|---|---|
| `03A_FlowStep.pkt` | 13 / 15 | Aprovado com aviso | Pendente | Pendente |
| `03B_Piloto01_Decisao.pkt` | 15 / 18 | Aprovado com aviso | Pendente | Pendente |
| `03C_Piloto02_Consultas.pkt` | 22 / 27 | Aprovado com aviso | Pendente | Pendente |

| Etapa | SHA-256 do PKT |
|---|---|
| 03A | `f12f2fb47e39b5555288ec2fb20afa59ccf34073da5d029e5d8d013ffdefa06a` |
| 03B | `7a63b04dcd0120a576bd682824e0ccbcf8703c6f9650518b6139a5e752104383` |
| 03C | `b91d3ebbcd9cef2c6d650a698d316bd9df15a373b0b2ffda19d582b3cd247b5a` |

- 03A insere um ponto auxiliar com ID novo em uma aresta do ramo Layout.
- Piloto 01 consulta `profil.IsValid`, executa um passo distinto por resultado
  e retorna ao fluxo original.
- Piloto 02 consulta `SA.IsLayout()`, `profil.IsValid` e `eg.IsValid`, em ordem.
  Na primeira condição verdadeira, executa o ramo correspondente. Três
  resultados falsos levam ao fallback. O ramo Layout e o fallback contêm
  pares ponto/link, e o link clonado usa o ponto remapeado do próprio ramo.
  As quatro rotas convergem na decisão original. O piloto exercita seleção de
  caminhos com dois targets e uma condição de modo.
- O aviso `GEOMETRY_ID_REUSED` já existe na base. O grafo editado de cada piloto
  não indicou ciclos, nomes duplicados, nós inalcançáveis ou referências de
  fluxo ausentes. A análise nativa restrita não apontou referências de
  disponibilidade nesses três grafos.
- Cada PKT foi reaberto como ZIP, com CRC e XML conferidos. O XAML foi o único
  membro com bytes alterados. O layout novo preserva as propriedades observadas
  e recalcula as rotas diretamente envolvidas. Os demais metadados são
  mantidos. As DLLs da base foram preservadas byte a byte e podem estar
  dessincronizadas em relação ao XAML editado. A validação visual e o
  abrir/salvar/reabrir no SAC 2026, o preview e a execução no Civil 3D seguem
  pendentes.

## Critérios de aceite e cobertura

- **Atendidos estruturalmente nos formatos exercitados.** Edição incremental
  por intervalos de bytes, reconexão, inserção de passos e decisões, convergência,
  clonagem com remapeamento e três PKTs gerados. Os hashes e os diagnósticos
  foram idênticos ao repetir a geração com as mesmas bases.
- **Disponibilidade por caminho implementada com cobertura estática.**
  `analyze_availability` usa a interseção das definições às entradas de uma
  junção. Emite `REFERENCE_MISSING` para símbolo explícito sem declaração
  conhecida e `AVAILABILITY_UNPROVEN` quando a declaração existe mas a análise
  não demonstra sua presença em todas as rotas. `analyze_native_availability`
  reconhece referências geométricas literais, variáveis e identificadores
  reconhecíveis em expressões. A análise considera os ramos possíveis e trata
  sequências e grafos aninhados como opacos à transferência. A validade de
  targets, a existência geométrica em execução, o VB dinâmico e o escopo
  arbitrário requerem evidência adicional.
- **Cobertura de edição delimitada.** Os comandos inserem em propriedades de
  aresta explícitas com metadado visual nativo e registram os nós com a forma
  de `x:Reference` observada. A leitura também reconhece referências em
  atributos. Para ampliar a inserção para uma aresta em atributo, é necessário
  um par SAC antes/depois em que `FlowDecision.True` ou `FlowDecision.False`
  inicialmente use `{x:Reference ...}` e passe a apontar para um nó novo, com a
  forma correspondente de registro do nó e do conector. A clonagem se aplica a
  regiões inline com saída comum e rejeita regiões ambíguas ou com Flowchart
  aninhado.
- **Testes.** Oito testes de grafo sem fixtures proprietários passaram, seis
  novos nesta continuação. A seleção com os demais testes executáveis passou
  em 38/38. A descoberta completa executou 45 testes e teve as mesmas sete
  falhas da base, por ausência de `tests/fixtures/solo_atual.pkt` e
  `tests/fixtures/manifest.json`. A validação Autodesk permanece pendente.
- O Sprint 04 e a implementação integral da r7e ficam fora desta entrega.

## Reprodução

Na raiz do repositório, depois de obter os dois exemplares indicados acima:

```sh
python -m unittest tests.test_flow_graph -v
python tools/sprint03_examples.py --base <SkladbaZdi.pkt> --aux-link <Trativod.pkt> --output artifacts/sprint03_nova
```

Substitua os caminhos entre sinais angulares pelos arquivos reais. O diretório
de saída deve ser novo.
