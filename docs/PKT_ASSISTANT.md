# PKT Engine no Subassembly Assistant

O Subassembly Assistant usa o executor local autorizado do Codex para chamar
`pkt-assistant`, instalado com o PKT Engine 0.7.0. A publicação da skill
privada preserva a identidade e o público do plugin. A skill orienta o agente.
O executor fornece Python, acesso aos arquivos explicitamente autorizados e
um diretório de trabalho local. O plugin instalado não possui servidor MCP.
Em um host somente com skills, entregar a especificação e seu diagnóstico.
Para execução nesses hosts, é necessário um serviço privado com ferramentas
MCP autenticadas, isolamento por trabalho e upload/download autorizado de
arquivos. A implantação de tal serviço exige infraestrutura e verificação
no host de destino.

## Instalação

Em Python 3.11 ou superior, crie um ambiente virtual e verifique o SHA-256 do
wheel do motor e dos wheels de dependências antes da instalação. Use o
`SHA256SUMS` e o `requirements.lock` entregues com a distribuição. O conjunto
offline fornecido foi montado para o Python e a plataforma do ensaio.

```sh
python -m venv .venv
.venv/bin/python -m pip install --no-index --find-links /caminho/release --require-hashes -r /caminho/release/requirements.lock
.venv/bin/pkt-assistant --version
```

No Windows, use `.venv\Scripts\python.exe` e
`.venv\Scripts\pkt-assistant.exe`. Para outra plataforma, prepare e verifique
um lock das dependências binárias compatíveis antes de instalar. O motor
não carrega as DLLs dos PKTs. O SAC e o Civil 3D continuam sendo usados
para ensaios Autodesk.

## Uso pelo agente

1. Consolide unidades, geometria, códigos, parâmetros, targets e precedência.
   Consulte o catálogo e os modelos autorizados antes de selecionar
   templates. Use pt-BR por padrão.
2. Para gerar ou editar, prepare a especificação JSON Schema v1 com hashes
   da base e das fontes. Use operações explícitas como `set_default`,
   `first_valid` e `layout`. Preserve a autoria e o original.
3. Em uma pasta de trabalho autorizada, use um arquivo JSON por operação e
   um nome novo para cada saída. O executor deve fornecer o caminho real
   do adaptador instalado. Guarde os diagnósticos com a especificação e os
   hashes do resultado.
4. Rode `validate_pkt` na saída e use `compare_pkt` para aferir o escopo
   da alteração. Informe separadamente geração, validação estrutural e
   confirmação em SAC/Civil 3D.

```json
{"operation":"generate_pkt","input":"projeto.json","output":"resultado.pkt"}
```

```sh
pkt-assistant --workspace /caminho/trabalho --timeout 300 pedido.json
```

| Operação | Campos |
| --- | --- |
| inspect_pkt | input, summary opcional |
| validate_pkt | input, com validação aprofundada |
| compare_pkt | input, other |
| validate_spec | input, check_sources opcional |
| generate_pkt | input, output |
| organize_flowchart | input, output, member/chart/nodes opcionais |
| localize_pkt | input, output, translations, language opcional |
| get_activity_catalog | nenhum campo além de operation |

`translations` aponta para um JSON com dicionários pt-BR e/ou en-US
com a estrutura `translations` do schema v1. `nodes` é uma lista de
caminhos ordinais. As operações retornam JSON com `engine_version`,
`adapter_schema_version`, `exit_code` e resultado ou erro. Código 1
indica diferença na comparação ou PKT inválido. Código 2 indica falha,
incluindo especificação inválida. Confira o JSON antes de repetir uma
operação que expirou, pois uma saída pode ter sido publicada imediatamente
antes do timeout.

O adaptador resolve caminhos e fontes no diretório autorizado, limita
JSON a 2 MiB e subprocessos a 1–600 s. Execute com permissões do usuário
e um workspace controlado, sem outros processos alterando os arquivos de
entrada simultaneamente. O motor publica PKTs sob um nome novo e depende
de um sistema de arquivos com suporte a hard links para publicação atômica.
A política de operação é local e não substitui o isolamento do host.
