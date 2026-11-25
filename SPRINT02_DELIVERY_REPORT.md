# PKT Engine — Sprint 02 (entrega experimental)

Data: 2026-11-25. Base Git do Sprint 01: `32abb0d`.

Git foi inicializado com código, testes e documentação. PKTs, fixtures locais e
relatórios extensos dos exemplares foram excluídos do versionamento. A factory
extrai fragmentos XAML de atividades reais, com origem SHA-256, membro e caminho.
Ela preserva o XAML existente, atribui `ActivityId` e IDs geométricos observados,
mantém namespaces do modelo e insere o clone em `Sequence` explícita.

O catálogo registra modelos observados de CreatePoint, CreateAuxPoint,
AuxIntersection, CreateLink, InternalVariableDefine, SetVariableValue e
SetMarkPointActivity. Autolink é uma propriedade de pontos nos exemplares.
CreateAuxLink não foi implementado: falta exemplar confiável. Modos de
posicionamento e conjuntos de argumentos permanecem documentados por ocorrência
no catálogo; a factory recusa troca de Positioning sem modelo nativo distinto.

`FlowStep`, `FlowDecision` e `Flowchart` têm descritores somente leitura.
A reconstrução de arestas e metadados visuais continua prevista para o Sprint 03.
A revisão r7e do solo reforçado serviu como referência de requisitos; nenhuma
alteração geométrica r7e foi aplicada.

Em `artifacts/sprint02_release/` há 10 PKTs experimentais com uma inserção cada,
gerados por `py tools/sprint02_examples.py --output artifacts/sprint02_release`.
O `summary.json` registra origem, IDs, validação e pendências por exemplo.
Um CreatePoint sem tipagem completa foi recusado; a barragem oferece outro
CreatePoint para homologação.

Estados dos exemplos: **validação estrutural aprovada com avisos**;
**abertura no SAC não testada**; **funcionamento no Civil 3D não testado**.
Os avisos de IDs geométricos reutilizados já existem nas bases e não provam
erro de execução. Esses exemplos são materiais de ensaio, não versões de projeto.

Testes novos cobrem clonagem, alocação de IDs, preservação de bytes, contexto
permitido e modo não observado. `py -m unittest discover -q` foi executado
fora do sandbox desta sessão, porque os diretórios temporários do Python eram
bloqueados nele: **37 testes em 11,874 s, OK**. Os fixtures locais estavam presentes.
Em checkout limpo, os testes dependentes desses PKTs não são reproduzíveis até
que os exemplares autorizados sejam colocados nos caminhos documentados.

Limite material: inserção de atividade em `Sequence` com XML estruturalmente
válido não prova que o SAC aceite o nó, sua posição no fluxo ou o layout.
Os dez exemplos exigem abertura e salvamento no SAC 2026 antes de qualquer
afirmação de compatibilidade funcional.
