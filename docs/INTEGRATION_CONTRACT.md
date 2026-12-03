# Contrato de integração do PKT Engine 0.6.0

## Distribuição e limites

O wheel independente fornece `pkt-engine`, `python -m pkt_engine` e o recurso
`pkt_engine/specification.schema.json`. Instale o wheel e a dependência
`jsonschema>=4.18,<5` em um Python compatível. O motor opera sobre arquivos
locais, não executa XAML, código VB ou DLLs e não precisa de Autodesk instalado.
O integrador futuro é responsável por escolher exemplares e autorizar seus
caminhos. PKTs e fixtures proprietários ficam fora da distribuição.

## Schema paramétrico v1

- `schema_version: 1`, `base: {path, sha256}` e `operations` são obrigatórios.
  `sources` fixa outros PKTs pelo hash, `templates` aponta fragmentos nativos
  por alias de pacote e caminho ordinal, e `dependencies` registra um DAG de
  dependências declaradas. O alias `base` é reservado.
- Caminhos de PKTs relativos são resolvidos a partir do diretório da
  especificação. Caminhos XML no destino são avaliados de novo antes de cada
  operação. Caminhos dos modelos sempre se referem ao exemplar original.
- `repeat` expande operações e `repeat_candidates` expande candidatos de
  `first_valid`. A expansão `{{indice}}` se dá em valores textuais. Os limites
  de expansão e profundidade de XML são aplicados antes da publicação.
- `first_valid.success_via` aceita o nome de um FlowStep nativo posterior
  e disjunto que já referencia a continuação original em linha. A operação
  torna esse passo comum ao caminho de sucesso e mantém a continuação no
  fallback. O grafo é validado após a movimentação.
- `language` aceita `pt-BR` (padrão) e `en-US`. `translations` contém um
  dicionário opcional por idioma. Os campos omitidos preservam o texto
  original. Especificações v1 anteriores mantêm suas saídas byte a byte.
- `rename_flow_name` é uma operação explícita com `chart`, `path`,
  `expected` e `name`. Altera o `x:Name` de um nó de Flowchart e as
  referências XAML explícitas do mesmo escopo, verifica colisões e compara
  a topologia. Ele não cobre outros identificadores, como nomes de
  parâmetros, targets, variáveis, geometria ou código VB dinâmico.

### Campos traduzíveis

| Chave | Seletores e campos existentes |
|---|---|
| `inputs` | Identificador XAML de parâmetro/target → `display_name` e/ou `description`. Atualiza os atributos de apresentação em XAML e nos espelhos ATC com o mesmo identificador. Pode acompanhar atributos já existentes em registros reconhecidos `Parameter`, `Target` ou `Param` de EMD/PVD/CDMD. |
| `activities` | `ActivityId` → `DisplayName` literal já existente. |
| `messages` | `ActivityId` de `CustomErrorReportActivity` → atributo `Message` literal. Mensagens com expressão são recusadas. |
| `enums` | `parameter`, `option`, `label` e `group` opcional para mapear o grupo EMD. Edita `DisplayName` existente da opção personalizada no ATC e no EMD quando identificado. |

As traduções são fornecidas pelo integrador. A localização acontece após a
compilação das operações. Expressões, seletores, namespaces, identificadores,
conexões, códigos, autoria, DLLs, valores de opções e demais bytes permanecem
preservados. Formas de espelho proprietárias e rótulos sem atributo nativo
exigem um exemplar e suporte adicional. A validação estrutural não cobre o
comportamento de apresentação no Autodesk.

## CLI e resultados

```sh
pkt-engine --version
pkt-engine inspect entrada.pkt --summary
pkt-engine validate entrada.pkt --deep
pkt-engine compare antes.pkt depois.pkt
pkt-engine layout entrada.pkt organizado.pkt --chart /0/3
pkt-engine validate-spec especificacao.json --check-sources
pkt-engine generate especificacao.json experimento.pkt
```

| Código | Resultado |
|---|---|
| 0 | Operação concluída, pacote válido ou comparação igual, conforme o comando. |
| 1 | Validação estrutural detectou erros ou `compare` encontrou diferença. `repack` sem edição pode publicar uma cópia e retornar 1 quando a origem já era estruturalmente inválida. |
| 2 | Uso incorreto, entrada ilegível ou operação recusada. Geração recusada não publica o PKT. |

Comandos operacionais retornam JSON em stdout. Erros de nível 2 usam JSON
em stderr com `schema_version`, `code`, `command` e `error`. Os códigos
de envelope são `USAGE_ERROR`, `IO_ERROR` e `OPERATION_ERROR`.
`--help` e `--version` usam texto. Relatórios `repack` e `layout` incluem `comparison` e `validation` versionadas. Diagnósticos
de validação têm `code`, `severity`, `member`, `path`, `message` e campos
aditivos de evidência. O integrador deve comparar códigos, não a prosa.
A auditoria `--deep` é explícita e não altera o comportamento da validação
histórica. Campos adicionais podem ser acrescentados sem mudar o schema v1.

O relatório de geração fornece hash canônico da especificação, dos PKTs e
fragmentos de origem, membros alterados, diagnósticos, localização e hash
final. `validate-spec` sem `--check-sources` valida o contrato sem ler PKTs.
`--check-sources` simula a compilação em memória. O processo preserva PKTs
originais e exige destino novo para publicação.

## Requisitos para o Sprint 07

O adaptador deverá fixar a versão do wheel e do schema, escolher um Python
validado, criar um ambiente isolado, verificar hashes de inputs e templates e
interpretar códigos sem misturar diagnósticos estruturais e Autodesk.
Planejar permissões de leitura de bases, escrita em destino novo, limites e
limpeza de temporários, coleta de stdout/stderr, prazo e cancelamento, e
registro por SHA-256 dos ensaios Autodesk. A integração deve transportar
dicionários de tradução versionados e a proveniência como entradas distintas
da lógica de engenharia. O executável legacy e a compilação Autodesk
continuam fora do processo do motor.

## Adaptador do Subassembly Assistant

O motor 0.7.0 mantém o JSON Schema v1 e inclui as operações nativas usadas
até a r7e H09. A CLI acrescenta `catalog` e
`localize entrada.pkt saida.pkt traducoes.json --language pt-BR`.
O [contrato do adaptador](PKT_ASSISTANT.md) descreve a operação por arquivo
JSON e os requisitos do executor local.
