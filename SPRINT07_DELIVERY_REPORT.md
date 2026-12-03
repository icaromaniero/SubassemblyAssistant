# Sprint 07 — Integração ao Subassembly Assistant

**26/11/2026.** Motor 0.7.0 com as extensões até a r7e H09. O contrato
JSON Schema v1 permanece compatível. O wheel contém o motor genérico,
o schema, o catálogo e o adaptador. Os PKTs de teste e as regras de
engenharia específicas ficam fora da distribuição.

## Integração entregue

O Subassembly Assistant
privado foi atualizado de 0.1.11 para 0.1.12 na release privada correspondente. A leitura da release salva
confirmou a skill revisada, as duas referências novas e a preservação
do prompt padrão, do público e do inventário existente.

O plugin contém uma skill por arquivos e referências, sem servidor MCP.
A skill usa `pkt-assistant` pelo executor autorizado do Codex. O adaptador
chama a CLI do wheel instalado, aplica limites de tempo e JSON, valida
os caminhos do workspace e publica as saídas em arquivos novos. Para
instalação, operação e limites, consulte [PKT_ASSISTANT.md](docs/PKT_ASSISTANT.md).
A [base de conhecimento](docs/PKT_NATIVE_KNOWLEDGE.md) consolida as
serializações, os diagnósticos e as correções H01–H09.

O agente executou o fluxo no ambiente Codex com Python 3.12.14 a partir
de um wheel instalado offline em ambiente virtual novo, com hashes
obrigatórios e `pip check` aprovado. A sessão ativa continuou expondo a
cópia anterior da skill, embora a fonte da release nova tenha sido
confirmada. O carregamento automático da 0.1.12 em uma nova sessão
não foi exercitado. Um host somente com skills precisa de um MCP
privado autenticado, executor isolado, volumes por trabalho e
transferência autorizada de entradas e saídas.

## Verificação e evidências

| Ensaio no executor Codex | Resultado |
| --- | --- |
| Inspeção de PKT e leitura do catálogo | Aprovadas. |
| Validação e compilação JSON | Aprovadas, com fontes fixadas por hash. |
| Alteração de parâmetro | Valor 2,5 conferido em XAML e ATC. |
| Decisões e fallback | Três consultas e saída False para o fallback conferidas no grafo. |
| Organização visual | Sem conflitos no Flowchart ensaiado. |
| Localização pt-BR | Traduções confirmadas e bytes fora das alterações preservados. |
| Validação aprofundada e comparação | Saída válida e diferenças reportadas pela CLI. |
| JSON inválido, sobrescrita e caminho fora do workspace | Rejeitados. A fonte manteve seu hash. |
| r7e H09 | Produzida pelo adaptador e comparada byte a byte com a H09 aceita. |

Os relatórios JSON estão em `artifacts/sprint07_delivery/`. O ensaio pode
ser repetido com `tools/verify_sprint07_adapter.py` e os dois fixtures
autorizados do Sprint 05. Passaram 71 testes unitários e 14 de integração.
Dois testes de integração históricos ficaram pendentes por falta do
manifesto. A verificação deste sprint foi estrutural e computacional.
Os resultados Autodesk anteriores permanecem associados às respectivas
revisões no [relatório r7e](R7E_DELIVERY_REPORT.md).

## Distribuição

- Wheel `pkt_engine-0.7.0-py3-none-any.whl`, SHA-256
  `3da96bd6e4dc1c1ae46d6872f598096ca4565c5219a97b28563e68a0a4652f06`.
- Bundle offline Linux x86_64, CPython 3.12, SHA-256
  `d7a239ed871f3837e99248c57014935f09eae2f9f7fc05ef659cfa8b0c1226fc`.
- `requirements.lock` e `SHA256SUMS` acompanham a distribuição. O bundle
  foi verificado sem PKTs, DLLs de modelos ou arquivos corporativos.
- O [relatório consolidado](ROADMAP_CLOSURE_REPORT.md) resume as entregas
  e as verificações ainda em aberto.
