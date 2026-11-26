# Matriz de homologação da r7e experimental

Registrar por execução o PKT e seu SHA-256, o build do SAC ou Civil 3D,
parâmetros, targets, resultado e evidência. Os ensaios Autodesk estão pendentes.

| Cenário | Preparação | Resultado esperado |
|---|---|---|
| Abertura e salvamento | Abrir cada PKT, inspecionar o Flowchart, salvar com outro nome, reabrir | Editor íntegro e topologia preservada após salvar. |
| Primeiro degrau | EG cruza a primeira face | Primeiro acerto encerra as consultas. P72 na face e P500 na extremidade externa à mesma cota. |
| Degrau intermediário | EG deixa as faces anteriores sem interseção. Usar terceira face no piloto 03 e 15ª no piloto 30. | Somente o primeiro cruzamento elegível fornece a cota e o afastamento. |
| Último degrau | EG cruza a 30ª face, sem solução anterior | Solução identificada no limite. Conferir o teto de blocos e o efeito das meias alturas no embutimento. |
| Limite comum | EG cruza a divisa de dois intervalos | Preferir o degrau superior quando ambos os limites forem válidos no SAC. |
| EG sem amostra | Alvo válido, sem dados no afastamento de um dos degraus | Saltar a interseção daquele degrau e prosseguir. |
| Fallback | Nenhuma face cruza a cota amostrada. Repetir com EG ausente. | Ramo original de AlturaFixa, sem gravar o mark da plataforma de EG. |
| Prioridade | Perfil e EG válidos. Repetir com perfil ausente. | Perfil prevalece quando válido. Sem perfil, EG pode iniciar a busca. |
| Lado e largura | Left e Right, DistanciaPlataforma de 0,75, 2 e 4,20 m, diferentes valores de NumeroPrimeiroPonto | Afastamento conforme entrada, orientação espelhada, Point Codes de P500 E99/D99 independentes da numeração inicial. |
| Largura zero | Perfil indisponível, EG válida, largura zero | Ramo original de altura fixa. |
| Inclinação | EG ascendente e descendente, altura de bloco positiva variável | Consulta no afastamento de cada face, com interseção horizontal limitada ao segmento. |
| Embutimento | Altura útil abaixo de 4 m, exatamente 4 m e acima de 4 m | Expressão usa 0,40 m até o limiar e 10% acima. Conferir realização na geometria de blocos inteiros e meias alturas. |
| Layout | Abrir preview Layout sem targets e alternar para Roadway | Layout original preservado. A busca e o novo mark ocorrem no Roadway com acerto EG. |
| Pontos marcados | Acerto EG e, separadamente, perfil e altura fixa | Um único InicioEmbutimento em P72 no acerto EG. BaseMuro em P501 e TopoEscavacao em P503. |
