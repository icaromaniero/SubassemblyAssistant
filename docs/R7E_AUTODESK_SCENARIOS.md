# Matriz de homologação da r7e experimental

Registrar por execução o PKT e seu SHA-256, o build do SAC ou Civil 3D,
parâmetros, targets, resultado e evidência. Os resultados relatados estão
registrados por revisão nas seções abaixo.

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

## Reteste H01

| Cenário | Verificação |
|---|---|
| Corredor com EG | Reimportar a H01, reconstruir o corredor e procurar o código InicioEmbutimento na lista de feature lines. Conferir continuidade nas estações consecutivas onde P72 é emitido. P500 deve manter E99/D99 e o link da plataforma deve manter Top. |
| Perfil entre blocos | Em uma seção com altura de bloco de 1 m e altura até o perfil de 5,10 m, conferir seis blocos inteiros e nenhum meio bloco adicional. |
| Perfil próximo do fim do bloco | Em uma seção com bloco de 1 m e altura até o perfil de 5,90 m, conferir seis blocos inteiros e um meio bloco adicional. |
| Perfil em cota de assentamento | Em 5,00 m com bloco de 1 m, conferir cinco blocos inteiros e um meio bloco adicional. |
| Prioridade e regressão | Ativar PerfilEmbutimento e EG na mesma seção e conferir prioridade do perfil. Em seguida, remover o perfil e repetir o ensaio de EG já aprovado pelo usuário. |

## Reteste H02

| Cenário | Verificação |
|---|---|
| Perfil e EG disponíveis | Com cotas diferentes, conferir P72 na face e no perfil e P500 na EG, a 2 m horizontais. Conferir a ligação Top entre eles. |
| Estações consecutivas com plataforma | Reconstruir o corredor e procurar pela feature line InicioEmbutimento. Conferir que ela acompanha o ponto na face nas estações que emitem P72. |
| Perfil sem amostra EG | Confirmar que o muro mantém a contagem e cota do perfil e segue sem plataforma nesse trecho. |
| EG sem perfil | Repetir o cenário já confirmado pelo usuário. Conferir plataforma horizontal, P500 na EG e Point Code em P72. |

## Reteste H03

| Cenário | Verificação |
|---|---|
| Perfil e EG, encontro externo a mais ou a menos de 2 m | Confirmar horizontalidade na cota do perfil, P500 sobre EG, código Top na plataforma e feature line InicioEmbutimento em P72. |
| Perfil e EG sem encontro horizontal externo | Confirmar o muro na cota do perfil e ausência da plataforma nesse trecho. |
| Apenas EG | Conferir o afastamento DistanciaPlataforma, com padrão de 2 m, e repetir o teste da feature line. |
| Lados Left e Right | Conferir se a interseção horizontal está voltada para fora da face nos dois sentidos. |

## Reteste H04

| Cenário | Verificação |
|---|---|
| Perfil com encontro horizontal externo na EG | O encontro define a largura, mesmo se diferente de 2 m. A plataforma permanece horizontal e P72 emite InicioEmbutimento. |
| Perfil sem encontro externo ou sem EG | Na mesma estação que perdeu a plataforma na H03, confirmar plataforma horizontal na cota do perfil, largura DistanciaPlataforma e código InicioEmbutimento em P72. |
| Somente EG | Repetir o afastamento DistanciaPlataforma com padrão de 2 m e conferir a feature line. |

## Reteste H05

| Targets | Resultado esperado em seção | Resultado esperado no corredor |
| --- | --- | --- |
| Perfil e EG com encontro externo, nos lados esquerdo e direito | P72 na face à cota do perfil. L671 horizontal termina na EG em P500, com largura livre. | Feature line InicioEmbutimento em P72. |
| Perfil e EG sem encontro externo ou sem cobertura na estação | P72 na face à cota do perfil. A plataforma fica ausente nessa seção. | O código InicioEmbutimento permanece disponível em P72. |
| Apenas perfil válido dentro do alcance do muro | P72 na face à cota do perfil. A plataforma fica ausente nessa seção. | O código InicioEmbutimento permanece disponível em P72. |
| Apenas EG | Mantém a busca de cima para baixo e o afastamento padrão de 2 m. | Feature line InicioEmbutimento em P72 quando houver solução. |

Verificar a estação em que o usuário observou a plataforma passando da EG
na H04, além de uma seção espelhada. Registrar targets associados, lado,
build Autodesk e SHA-256 do PKT ensaiado.

## Reteste H06

Reaplicar os cenários da H05 ao PKT H06. Priorizar a estação da imagem em
que a EG cruza a horizontal e a plataforma ainda estava ausente. Ensaiar
o lado espelhado e uma seção com EG apenas para o lado interno. Neste
último caso, espera-se P72 com InicioEmbutimento e ausência da plataforma.

## Reteste H07

Na H06, o usuário confirmou a plataforma com target de elevação e
reportou perda das regras de embutimento ao retornar ao modo somente EG.
Na H07, retestar os dois modos na mesma seção. Para somente EG, medir a
diferença entre P72 e a base do muro e verificar o mínimo de 0,40 m ou
10% da altura útil, o que for maior. Conferir se a parte enterrada do
último bloco inteiro é descontada antes de incluir meias alturas.
Verificar também o fallback por altura fixa. Próximo ao limite de
30 blocos, registrar se a capacidade do fluxo é suficiente para o
embutimento calculado.


### Resultado informado pelo usuário em 26/11/2026

Arquivo identificado pelo contexto como `SoloReforcado_Aterro_r7e_30_H07_EXPERIMENTAL.pkt`.
SHA-256 do exemplar entregue `0b74b5abf0277591757fc016d49ed2ebc7a097837161549068a9e6c11d386214`.

| Ensaio no Civil 3D | Resultado informado |
| --- | --- |
| Embutimento no modo somente EG | Funcionamento confirmado. |
| Comparação entre as duas superfícies | Definição do talude de escavação confirmada. |

Evidência enviada na conversa em vista do corredor e em seção.
Build, parâmetros da estação e valores medidos não foram informados.

No reteste complementar da H07, o usuário confirmou plataforma e feature line
no modo elevação, largura de 2 m no modo somente EG e funcionamento no SAC.
O fallback falhou no Civil 3D: sem EG, alterações na altura fixa mantiveram
o muro em 30 m.

## Reteste H08

No Civil 3D, desassociar os targets EG e PerfilEmbutimento, atualizar o
corredor e comparar duas alturas fixas abaixo do limite. Com AlturaBloco
de 1 m, ensaiar 2 m e 10 m de AlturaMuro. A contagem esperada é de dois
blocos inteiros e uma meia altura no primeiro caso, e dez inteiros e duas
meias alturas no segundo. Repetir com EG associada, mas sem encontro válido,
para confirmar o mesmo fallback. Conferir também a plataforma no modo
elevação e os 2 m no modo somente EG.

O usuário confirmou a altura fixa correta na H08. As alturas ensaiadas e o
build Autodesk não foram informados.

## Reteste H09

Em altura fixa, sem EG ou perfil ativos, verificar em seção o ponto P72
na face na cota P1.Y − AlturaMuro. Confirmar a feature line de código
InicioEmbutimento no corredor, inclusive sem a plataforma. Repetir com
EG associada e sem encontro válido. Conferir P72 e a plataforma também
nos modos com perfil e com somente EG.

### Resultado informado pelo usuário em 26/11/2026

No Civil 3D, o usuário confirmou que InicioEmbutimento foi gerado no
reteste da H09 em altura fixa e autorizou o encerramento dos sprints.
A revisão associa-se ao PKT entregue com SHA-256
`f99fef466332a428f7f3c6b82b1458794a878780640d158de5b2d5d341e05d20`.
O build e o resultado do ensaio próximo ao limite de 30 blocos não
foram informados.
