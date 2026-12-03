# Sprint 06 — confiabilidade, localização e distribuição

> **Encerrado em 26/11/2026.** A entrega computacional v0.6.0 foi aprovada
> e a aplicação real r7e foi aceita no escopo dos ensaios informados pelo
> usuário. O [relatório da r7e](R7E_DELIVERY_REPORT.md#fechamento-dos-sprints-05-e-06)
> registra os resultados por revisão e as pendências históricas. As seções
> abaixo preservam o estado na data da entrega original.

Data: 26/11/2026. Entrega independente `pkt-engine 0.6.0`. A geração da r7e
continua bloqueada pela ausência da base exata. A integração definitiva ao
Subassembly Assistant fica para o Sprint 07.

## Validação e regressão

- `validate --deep` verifica espelhos de parâmetros escalares em XAML/ATC,
  tipos e valores literais observados, vínculo de preview de targets, chaves
  e tipos de argumentos para posicionamento em superfície, delimitadores
  básicos em expressões VB, referências de fluxo e disponibilidade
  estática de símbolos por caminho. Referência inexistente e disponibilidade
  não comprovada têm diagnósticos distintos.
- A auditoria relaciona XAML, ATC, CFG e DLL pelo nome-base, registra
  `CreatedWith`, referências ATC, formato PE/CLR e hashes de membros. Nos
  ensaios localizados, CFG e DLL mantiveram os bytes. A classe indicada pelo
  ATC continua apontando para a mesma DLL. A correspondência em execução
  com o XAML e a recompilação pelo SAC continuam sem evidência individual.
  O auditor retorna `compiled_sync: not_verified` para esses pacotes.
- A CLI mantém os códigos 0/1/2, imprime JSON versionado, e distingue
  erro de uso, I/O e operação. Compatibilidade com o JSON v1 e exceções
  históricas constam do [contrato de integração](docs/INTEGRATION_CONTRACT.md).
- Passaram 59 testes unitários e 8 integrações em cada uma das quatro
  versões Linux de CPython 3.11 a 3.14. Oito integrações foram puladas em
  cada versão pelos fixtures proprietários ausentes. O runner distingue
  `available_passed` de `complete` e tem a opção `--require-all`.
  A [matriz](docs/PYTHON_COMPATIBILITY.md) identifica o ambiente e a versão
  exata de cada ensaio.

## Desempenho

Três repetições por cenário sintético, CPython 3.12.14 em Linux x86-64.
Tempos em segundos, mediana. As três saídas mantiveram arestas e topologia,
foram idempotentes e passaram na inspeção de colisões.

| Decisões | Nós | Arestas | Leitura | Dependências por caminho | Layout |
|---:|---:|---:|---:|---:|---:|
| 30 | 62 | 92 | 0,008 | 0,028 | 0,047 |
| 100 | 202 | 302 | 0,023 | 0,107 | 0,197 |
| 300 | 602 | 902 | 0,069 | 0,238 | 1,106 |

São medições de grafos sintéticos com decisões, convergência e fallback.
Não representam tempo de execução no Autodesk. O JSON conserva as amostras
individuais e os hashes, e `tools/benchmark_flowcharts.py` reproduz o ensaio.

## Localização

O schema v1 aceita `language` e `translations`. O padrão é pt-BR, com en-US
como opção. A revisão preserva textos omitidos, inclusive nas especificações
v1 anteriores. As traduções vêm das tabelas da especificação e são aplicadas
depois das operações de geração.

| PKT | Campos alterados | SHA-256 |
|---|---:|---|
| `Ensaio_Parametrico_03_pt-BR.pkt` | 26 | `4980e5eb7e5b8345d51d0d2eb02782fea5ad74371847cdfa886f48468291489d` |
| `Ensaio_Parametrico_30_pt-BR.pkt` | 26 | `408ca7eb6f760e44dc48ccf089832987775ead57b48a4fe6bcde493472a7bf51` |

Cada ensaio alterou 10 atributos no XAML, 14 no ATC e 2 no EMD. A reversão
somente dos intervalos registrados de apresentação restaurou, byte a byte,
todos os membros dos ensaios originais do Sprint 05. Isso preservou
geometria, topologia, expressões VB, códigos, identificadores, autoria e
componentes compilados. Ambos passaram no modo `--deep` com o aviso conhecido
`GEOMETRY_ID_REUSED`. Foram testados o inglês, os espelhos XAML/ATC/EMD, a
recusa de mensagens que contêm expressão e a compatibilidade com v1 sem
idioma. A operação independente `rename_flow_name` remapeia referências
explícitas de `x:Name` de Flowchart, verifica colisões e valida a topologia.
Renomear variáveis, parâmetros, targets, IDs geométricos ou usos dinâmicos
requer outra operação compatível, fora da cobertura atual.

## Base do Solo Reforçado e homologação

O caminho Windows da base, corrigido pelo usuário após a entrega, é
o caminho autorizado da base original.
O ambiente atual é Linux e não expõe esse volume ou um conector ativo para o
OneDrive do caminho registrado. A busca nas áreas de arquivos disponíveis
não encontrou o hash `48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1`
nem uma revisão posterior identificável. Os fixtures autorizados de ensaio
público estavam disponíveis e foram usados. Os três fixtures originais do
Sprint 01 e o manifesto permanecem ausentes.

Com a base original disponibilizada, o processo começa com
`python tools/audit_solo_r7e.py tests/fixtures/solo_atual.pkt`. Uma revisão
divergente exige identificação, hash, comparação com a registrada quando
ambas estiverem disponíveis e confirmação antes de ser usada. Nenhum PKT da
r7e foi gerado nesta entrega.

O [registro Autodesk](docs/AUTODESK_HOMOLOGATION.md) conserva a confirmação
geral do Sprint 04 e distingue arquivos e tipos de ensaio. Não foram fornecidos
novos resultados individuais.

## Distribuição

O wheel e o sdist estão em `artifacts/sprint06_delivery/distribution/`.
Ambos foram inspecionados para confirmar a exclusão de PKTs proprietários e
fixtures, e o wheel contém o JSON Schema v1. Instalação e geração com o wheel
foram verificadas em ambientes novos e a partir de diretórios externos ao
checkout. `SHA256SUMS.txt` registra as impressões dos dois arquivos.

Reprodução dos ensaios disponíveis:

```sh
python tools/run_regression.py
python tools/benchmark_flowcharts.py
python tools/sprint06_localized.py --output artifacts/sprint06_nova
pkt-engine validate artifacts/sprint06_delivery/Ensaio_Parametrico_30_pt-BR.pkt --deep
```

Os requisitos de execução e distribuição para o Sprint 07 estão no
[contrato de integração](docs/INTEGRATION_CONTRACT.md). O adaptador deverá
fixar as versões e hashes, separar resultados estruturais e Autodesk e
gerenciar permissões e temporários.

### Complemento após o recebimento do PKT-base

O anexo `SoloReforcado_Aterro.pkt` tem 48.361 bytes e corresponde
exatamente ao SHA-256 registrado. A cópia local `tests/fixtures/solo_atual.pkt`
foi restaurada, com comparação byte a byte ao anexo. A regressão passou com
59 testes unitários e 14 integrações. As duas integrações dependentes do
manifesto histórico ainda foram puladas.

A auditoria encontrou um Flowchart com 175 nós, 242 arestas e formatos
reconhecidos pelo motor. O SAC de origem está registrado no CFG como
`ForVail 13.8.946.0`. O ATC referencia o próprio XAML e o PKT não tem DLL.
A validação aprofundada passou com um aviso de IDs geométricos reutilizados
e 157 ocorrências de disponibilidade estática não comprovada. Um ensaio
do organizador em memória reduziu 505 diagnósticos visuais a zero,
preservou as arestas e foi idempotente.

A base já declara `DistanciaPlataforma = 2`, mas a consulta preliminar
a EG (`ActivityId=901`) parte de P1, e P500 é criado a partir desse ponto
auxiliar. As interseções usam P500 na busca existente. A variável
`CodigoP99` está ausente. O único Mark Point `InicioEmbutimento` referencia
P500, enquanto a r7e especifica P72. O Mark Point `BaseMuro` referencia
P501. O ramo de altura fixa já produz AP901 com `-AlturaMuro`.
Esses resultados descrevem a base auditada. Os experimentais de três e
30 degraus e a homologação no Autodesk continuam pendentes.

Evidências em `artifacts/sprint06_delivery/r7e-base-audit.json`,
`r7e-base-validation.json` e `r7e-restored-regression.json`.
