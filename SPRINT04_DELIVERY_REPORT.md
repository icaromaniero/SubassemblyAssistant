# Sprint 04 — organizador visual de Flowcharts SAC

Data: 26/11/2026. O escopo estrutural foi implementado e verificado no caso
sintético e nos três PKTs do Sprint 03. O usuário aprovou o Sprint 04 na
continuação e informou que os PKTs experimentais abriram e funcionaram.
A versão Autodesk, os pacotes verificados individualmente e os resultados
de abrir/salvar/reabrir, preview, recompilação e Civil 3D não foram
especificados. A auditoria da base exata e a suíte legada completa
permanecem pendentes.

## Implementação

- `pkt.py layout ENTRADA SAÍDA` organiza um Flowchart hierarquicamente. As
  arestas determinam os níveis e as decisões distribuem os ramos True e False.
  As junções ficam depois de todos os predecessores. Nas convergências longas,
  os conectores recebem canais separados antes da chegada ao nó comum.
- O roteador usa segmentos ortogonais e evita o interior das caixas das
  atividades. A verificação aponta sobreposições, conectores diagonais,
  conectores que cruzam caixas e terminais fora do perímetro do nó.
- O modo localizado recebe um ou mais `--node CAMINHO`. As outras caixas e
  arestas sem extremidade na seleção são preservadas. O grupo selecionado é
  organizado próximo à posição atual e deslocado caso haja conflito com
  conteúdo fixo. Conflitos preexistentes entre itens fixos são relatados.
- A edição lexical limita-se às folhas nativas `ShapeLocation`, `ShapeSize`,
  `ConnectorLocation`, `TrueConnector` e `FalseConnector`, mais `Width` e
  `Height` do canvas selecionado, quando presentes. `ShapeSize` tem a
  representação numérica normalizada, mantendo largura e altura físicas.
  Nós internos de Flowcharts aninhados permanecem no seu próprio escopo.
- A CLI mantém a origem e recusa sobrescrever o destino. Publica somente após
  a verificação do layout e da estrutura PKT. Os outros membros do ZIP são
  preservados byte a byte.

## Evidências e critérios de aceite

Arquivos em `artifacts/sprint04_delivery/`. Incluem três PKTs, os pares SVG
antes/depois, o XAML sintético antes/depois e `summary.json` com hashes e
diagnósticos. Os números de nós excluem o símbolo de início.

| Caso | Nós / conectores | Diagnósticos visuais antes → depois | PKT resultante |
|---|---:|---:|---|
| 03A · FlowStep | 13 / 15 | 2 → 0 | `03A_FlowStep_Organizado.pkt` |
| 03B · decisão | 15 / 18 | 7 → 0 | `03B_Piloto01_Decisao_Organizado.pkt` |
| 03C · consultas e fallback | 22 / 27 | 22 → 0 | `03C_Piloto02_Consultas_Organizado.pkt` |
| Sintético · 30 decisões, 30 respostas, fallback e convergência | 62 / 92 | 202 → 0 | XAML e SVG |

- **Sobreposição e coerência.** Nenhum nó organizado se sobrepôs a outro.
  Cada conector resultante é ortogonal, liga as extremidades previstas pelo
  grafo e evita o interior de todas as atividades. As rotas podem cruzar-se
  entre si ou compartilhar a chegada a um nó comum.
- **Lógica e geometria preservadas.** Restaurar somente as folhas visuais
  alteradas recupera exatamente os bytes dos XAMLs de entrada. Nós, arestas,
  referências e identificadores mantiveram sua estrutura. Expressões, códigos,
  parâmetros e geometria serializada mantiveram seus bytes. Nos três PKTs, o
  XAML foi o único membro alterado.
- **Determinismo e idempotência.** A segunda execução em cada XAML organizado
  produziu bytes idênticos. Duas gerações independentes produziram os mesmos
  PKTs, SVGs, XAMLs e resumo. A saída da CLI para 03C igualou o PKT do gerador.
- **Regressão.** Passaram 46 testes unitários e os três testes de integração
  dos PKTs do Sprint 03. Oito testes de integração foram pulados por falta de
  `tests/fixtures/solo_atual.pkt` e `tests/fixtures/manifest.json`, incluindo a
  nova auditoria da revisão exata do Solo Reforçado.
- **Validação estrutural dos PKTs.** Os três passaram com
  `GEOMETRY_ID_REUSED`, aviso herdado da base. Na entrega original, a
  verificação no SAC e no Civil 3D estava marcada como **não testada**.
  A confirmação geral posterior está registrada na abertura deste relatório.

| PKT | SHA-256 |
|---|---|
| 03A | `f46f0c1787375c96cc897a73cc460718fad560ea69b6c7163f6c62f1d0a5d0b7` |
| 03B | `9263a5f9799a03756417c3b0f37453a854e3b482f240fd9601699ec88726adf9` |
| 03C | `57420331a9467685ba94f0150d3cc3477cd7b219eb741dd5a1b3af1fe6a11ea9` |

## Versão nativa e componentes compilados

Os modelos `SkladbaZdi` e `Trativod` usados no Sprint 03 têm
`CreatedWith/Version=ForMatterhorn` e `VersionNumber=12.0.842.0` no CFG.
As fontes e seus hashes estão no [relatório do Sprint 03](SPRINT03_DELIVERY_REPORT.md).
Os exemplos de origem são observações de serialização. Sua compatibilidade
com o SAC 2026 e a dos derivados ainda não foi homologada nesta entrega.

O ATC dos três pilotos aponta `Subassembly.VyskaZdi_DleSkladebnehoRozmeru`
para `d6a25473ded240f58e9ff92e223605ba.dll`. A inspeção estática identifica a
DLL como PE32/.NET e encontra referências textuais a proxy de classe e nome
XAML. Os PKTs organizados preservam a mesma DLL de entrada, de SHA-256
`0a4e904d461b409fd8dbdc53d46085abc56f8a8b1c5fb3a1453c2eef51bb564e`.
Esta evidência confirma que a CLI não recompila e que o ATC continua apontando
para um membro existente. A seleção em runtime entre o XAML externo e o
conteúdo compilado, assim como a recompilação no SAC, continua indeterminada.

A comparação de homologação deverá registrar abertura e preview dos PKTs do
Sprint 03 de entrada e dos organizados, depois salvar com outro nome no SAC
2026, reabrir e comparar CFG, ATC, DLL e XAML. A comparação precisa considerar
que as DLLs já existiam antes das alterações de grafo do Sprint 03. O resultado
no Civil 3D deve ser registrado separadamente, por condição e fallback.

## Formatos de aresta e lacunas para a r7e

O organizador lê `StartNode`, `Next`, `True` e `False` em elementos de
propriedade com nó inline ou `x:Reference`. Também aceita a extensão de
markup em atributos e `x:Reference Name="…"`. Os pilotos cobrem os elementos
inline e as referências com texto, e o sintético cobre as outras duas formas.
A edição requer grafo acíclico, com nós alcançáveis e sem referências
ambíguas, além das folhas visuais nativas existentes nas portas usadas.

A revisão `48830b12…` de `SoloReforcado_Aterro.pkt` está ausente. O catálogo
histórico registra as formas observadas e usa exemplos de barragem e
`solo_v04.pkt` para Flowchart, com exemplos de FlowStep/FlowDecision da
barragem. Ele não atribui cada forma de aresta à base exata do Solo Reforçado.
Por isso, a presença ou ausência de `FlowSwitch.Cases/Default`, referências
fora do escopo do Flowchart e variantes sem `ShapeLocation`, `ShapeSize` ou
um `PointCollection` por porta continua por verificar nessa revisão. Esses
formatos têm lacunas de cobertura explícitas no organizador. A auditoria
`--solo` registra a contagem por porta e forma e aponta nós/propriedades
incompatíveis quando o PKT com o hash esperado estiver disponível.

## Reprodução

Na raiz do repositório, com `src` no PYTHONPATH ou o pacote instalado:

```sh
PYTHONPATH=src python -m unittest discover -s tests -t . -v
PYTHONPATH=src python -m unittest discover -s tests/integration -v
python tools/sprint04_evidence.py --output artifacts/sprint04_nova
python pkt.py layout artifacts/sprint03_delivery/03C_Piloto02_Consultas.pkt teste_layout.pkt --chart /0/3
```

A geração lê os três PKTs do Sprint 03. Use `--input` para outro diretório e
`--solo tests/fixtures/solo_atual.pkt` para incluir a auditoria da revisão exata.
O sintético simula a estrutura de controle da r7e. O Sprint 05 e a geometria
definitiva do Solo Reforçado permanecem fora desta entrega.
