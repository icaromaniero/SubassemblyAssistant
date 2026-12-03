# PKT Engine — Sprint 01

## Sprint 06 — distribuição, auditoria e localização

O pacote `pkt-engine 0.6.0` inclui CLI e JSON Schema v1. Use
`pkt-engine validate arquivo.pkt --deep` para auditar espelhos de parâmetros,
targets, expressões reconhecidas, disponibilidade por caminho e membros
compilados. A configuração de localização aceita `pt-BR` e `en-US`.
Veja o [contrato](docs/INTEGRATION_CONTRACT.md), a
[matriz Python](docs/PYTHON_COMPATIBILITY.md) e o
[relatório do Sprint 06](SPRINT06_DELIVERY_REPORT.md).
A suíte consolidada roda com `python tools/run_regression.py`.

## Sprint 05 — especificações paramétricas

Valide o JSON v1 ou compile um PKT usando entradas fixadas por SHA-256:

```powershell
py pkt.py validate-spec especificacao.json
py pkt.py validate-spec especificacao.json --check-sources
py pkt.py generate especificacao.json experimento.pkt
```

O [schema](src/pkt_engine/specification.schema.json) descreve as operações de
declaração, edição, repetição, primeira solução válida, fallback e organização
visual. Os caminhos de pacotes relativos são resolvidos a partir do diretório
da especificação. A CLI escreve o relatório JSON em stdout. Veja os exemplos
nativos, requisitos de modelos e limites no [relatório do Sprint 05](SPRINT05_DELIVERY_REPORT.md).

## Sprint 04 — organizador visual de Flowcharts

O comando `layout` organiza os níveis, ramos, junções e conectores de um
Flowchart e escreve um PKT novo com mudanças localizadas nos metadados visuais.

```powershell
py pkt.py layout entrada.pkt organizado.pkt --chart /0/3
py pkt.py layout entrada.pkt trecho.pkt --chart /0/3 --node /0/3/2/0
```

Use `--member` se o pacote tiver mais de um XAML, `--chart` se o XAML tiver
mais de um Flowchart e repita `--node` para selecionar mais de um nó no modo
localizado. O JSON inclui diagnósticos de layout antes/depois. Os caminhos
ordinais podem ser consultados com `inspect`.

Com o pacote instalado ou `src` no PYTHONPATH, execute
`python -m unittest discover -s tests -t .` para a suíte unitária e
`python -m unittest discover -s tests/integration` para os ensaios com PKTs
locais. Os testes que dependem de arquivos ausentes ficam marcados como
`skipped`. Consulte o [relatório do Sprint 04](SPRINT04_DELIVERY_REPORT.md)
para a geração de evidências e o estado da homologação.

## Sprint 03 — edição experimental de Flowcharts

`pkt_engine.flow_graph.read_graph(xaml, chart_path)` lê nós, conexões,
alcançabilidade, referências ausentes e ciclos. `rewire_reference` altera uma
referência existente. Em `pkt_engine.flow_edit`, `insert_flow_step`,
`insert_flow_decision`, `insert_progressive_decisions` e `clone_subgraph`
produzem XAML editado com exemplares nativos e mudanças localizadas.
`pkt_engine.flow_analysis` verifica definições de pontos, links e variáveis
nos caminhos do grafo. Consulte [o relatório](SPRINT03_DELIVERY_REPORT.md)
para os formatos suportados, os PKTs, a reprodução e a homologação pendente.

## Sprint 02 — clonagem experimental

`pkt_engine.activity_factory.extract_template(package, path)` extrai uma
atividade nativa real com SHA-256, membro, caminho, namespaces, propriedades e
tipos dos argumentos observados. `insert_activity(package, template,
sequence_path, properties)` devolve somente o XAML alterado e os IDs atribuídos.
A inserção aceita `Sequence` explícita; a chamada é experimental e deve ser
homologada no SAC antes de uso em projeto. O modelo de Flowchart em
`pkt_engine.flow_model` é somente leitura.

Execute `py tools/sprint02_examples.py --output artifacts/minha_homologacao`
para gerar PKTs locais de teste a partir dos exemplos disponíveis. O diretório
deve ser novo. Consulte `SPRINT02_DELIVERY_REPORT.md` antes de abrir no SAC.

Motor Python independente para inspeção, comparação, edição controlada e
reempacotamento de PKTs. Usa biblioteca padrão; não precisa de Autodesk instalado
para a validação estrutural. **Não certifica abertura no SAC nem funcionamento
no Civil 3D.** Não executa DLLs ou expressões do pacote.

## Uso rápido

Na pasta do projeto, com Python 3.11+ (execução verificada em 3.14.5):

```powershell
py pkt.py inspect tests/fixtures/solo_atual.pkt --summary
py pkt.py inspect tests/fixtures/solo_atual.pkt > inventario.json
py pkt.py validate tests/fixtures/solo_atual.pkt
py pkt.py repack tests/fixtures/solo_atual.pkt solo_copia.pkt
py pkt.py compare tests/fixtures/solo_atual.pkt solo_copia.pkt
py pkt.py inspect tests/fixtures/solo_atual.pkt --summary --extract extraido_novo
```

Os destinos PKT e de extração devem ser novos. A CLI recusa sobrescrita, inclusive
do próprio arquivo de entrada. `inspect` completo inclui localizadores de
elementos, namespaces, identificadores, referências e metadados visuais.
`--summary` omite as listas extensas, preservando contagens e hashes.

Instalação opcional: `py -m pip install .` disponibiliza `pkt-engine`.
A execução sem instalação por `pkt.py` foi testada; instalar exige um ambiente
com pip/setuptools. Também é possível usar `python -m pkt_engine` com `src`
no `PYTHONPATH`. A camada paramétrica requer `jsonschema`, instalado com o pacote. Os comandos anteriores usam a biblioteca padrão.

## Edição controlada

Cada patch identifica um membro, um caminho ordinal do índice XML, uma propriedade
existente, o valor anterior decodificado e o novo valor. `/0` é a raiz; `/0/2/1`
é o segundo filho elemento do terceiro filho elemento da raiz. Comentários e
espaços não contam como filhos. O caminho é específico daquela versão do arquivo;
não é um XPath nem um identificador persistente para revisões diferentes.

Exemplo real e reproduzível, somente de rótulo:

```powershell
py pkt.py repack tests/fixtures/solo_atual.pkt solo_rotulo_teste.pkt --patch artifacts/sprint01/edit-demo.patch.json
py pkt.py compare tests/fixtures/solo_atual.pkt solo_rotulo_teste.pkt
```

Formato de cada objeto na lista JSON:

```json
{
  "member": "nome-real-do-membro.xaml",
  "path": "/0/2/1",
  "attribute": "DisplayName",
  "expected": "rótulo anterior",
  "value": "rótulo novo"
}
```

Esse trecho descreve o formato; use o patch real fornecido para executar o
exemplo. Atributos com namespace usam `{URI}nome`, nunca um prefixo presumido.
Para texto de um elemento folha, substitua `attribute` por `"text": true`.
Não é permitido usar ambos, adicionar propriedades, editar IDs ou namespaces,
alterar nós, eliminar comentários/CDATA ou escrever em elementos mistos.
O texto deve ser uma folha com tags explícitas. UTF-16 pode ser inspecionado,
mas sua edição é recusada. Patches de valor idêntico preservam os bytes.

As alterações são escapadas e aplicadas apenas aos intervalos selecionados;
o documento não é reserializado. Precondições e valores decodificados após a
edição são conferidos. A CLI valida estruturalmente o candidato antes de publicar
uma edição. Um pacote já inválido pode ser copiado sem patches, com retorno 1;
isso não transforma sua validação em aprovação.

Alterações de parâmetros não sincronizam automaticamente ATC, EMD ou expressões.
Quando necessário, forneça patches explícitos para cada propriedade envolvida.
Reempacotar não recompila DLLs.

## Retornos e dados

| Código | Significado |
|---|---|
| 0 | Operação concluída; validação sem erros; comparação com conteúdo igual |
| 1 | Validação estrutural com erros ou comparação com diferenças |
| 2 | Entrada/operação rejeitada, I/O ou erro de uso |

Resultados e diagnósticos de validação estão no JSON em stdout; erros de
operação estão em stderr. `--help` e erros de argumentos usam argparse.
Avisos não tornam `valid` falso. `schema_version: 1` identifica os relatórios.
Os estados `structural_validation`, `sac_opening` e `civil3d_execution` são
independentes. Nenhum histórico de confirmação é propagado para um arquivo novo.

`compare` separa identidade do ZIP externo e igualdade dos membros descomprimidos.
A comparação XML inclui QNames, bindings de namespace, atributos e texto/filhos
ordenados. Espaços são significativos. Comentários e instruções de processamento
continuam detectáveis pela diferença de bytes, mas não entram na comparação
estrutural XML. Inserções podem deslocar caminhos e produzir várias diferenças.

## API para integração futura

```python
from pkt_engine.package import Package
from pkt_engine.inventory import inspect_package
from pkt_engine.validation import validate_package
from pkt_engine.editing import patch_package
from pkt_engine.comparison import compare_packages

source = Package.read("entrada.pkt")
inventory = inspect_package(source)
report = validate_package(source)
source.repack("copia_nova.pkt")
```

`Package.entries` é um mapa somente leitura de nome → bytes.
`patch_package(source, lista)` devolve apenas os membros modificados, sem I/O;
`source.repack(destino, replacements)` escreve esses bytes sem interpretar sua
semântica. Quem integra essa API de baixo nível deve validar candidatos, como faz
a CLI, antes de publicar edições. `XmlDocument` oferece `nodes`, `by_path`,
`attributes`, `spans`, `namespaces`, `parent` e `children` para navegação.
Não há importação do plugin nem regras geotécnicas no núcleo.

## Testes e evidências

```powershell
py -m unittest discover -v
py tools/verify_delivery.py --output artifacts/nova_verificacao
```

`--check-originals` confere também os caminhos originais registrados no manifesto;
essa opção depende dos arquivos locais da máquina de origem. Sem ela, a suíte
é reproduzível a partir das cópias em `tests/fixtures`. O gerador exige um diretório
novo e produz inventários, diagnósticos, comparações, catálogo, round-trips e
uma edição demonstrativa de rótulo.

Ver [relatório de entrega](SPRINT01_DELIVERY_REPORT.md),
[arquitetura](ARCHITECTURE.md), [limitações](KNOWN_ISSUES.md) e
[próximas etapas](ROADMAP.md). A proveniência e os hashes estão em
`tests/fixtures/manifest.json`; a autoria dos exemplos é preservada. As cópias
de teste não conferem autorização de redistribuição dos materiais de terceiros.

O Subassembly Assistant usa o executável `pkt-assistant` para chamar as
operações do motor via JSON. Consulte a [instalação e o contrato do adaptador](docs/PKT_ASSISTANT.md).
