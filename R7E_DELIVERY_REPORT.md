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
