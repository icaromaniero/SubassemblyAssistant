# Registro de homologação Autodesk

A confirmação do usuário ao encerrar o Sprint 04 foi geral. Os experimentais
abriram e funcionaram, sem identificação individual de arquivo, aplicativo,
build ou cenário. O relato permanece em nível de sprint e não preenche as
células por suposição. A aprovação do Sprint 05 refere-se ao escopo estrutural.

| Arquivo | Abrir no SAC | Preview | Salvar e reabrir | Recompilação | Executar no Civil 3D |
|---|---|---|---|---|---|
| 03A_FlowStep_Organizado.pkt | — | — | — | — | — |
| 03B_Piloto01_Decisao_Organizado.pkt | — | — | — | — | — |
| 03C_Piloto02_Consultas_Organizado.pkt | — | — | — | — | — |
| Ensaio_Parametrico_03.pkt | — | — | — | — | — |
| Ensaio_Parametrico_30.pkt | — | — | — | — | — |
| Ensaio_Parametrico_03_pt-BR.pkt | — | — | — | — | — |
| Ensaio_Parametrico_30_pt-BR.pkt | — | — | — | — | — |

`—` significa resultado individual não fornecido. Para registrar um ensaio,
associe o SHA-256 do arquivo, a versão/build do Autodesk, o tipo de ensaio,
as condições e o resultado. Use os hashes dos relatórios dos respectivos
sprints. Registre separadamente a validação estrutural fornecida pelo motor.

A confirmação da barragem corrigida no Civil 3D em 05/11/2026 permanece no
registro histórico do Subassembly Assistant. Ela se aplica ao arquivo
corrigido que o usuário testou.

## Retorno do Solo Reforçado r7e

O usuário relatou abertura no SAC e Civil 3D e funcionamento da consulta EG a
2 m e do início do embutimento. Relatou ausência da feature line do ponto
marcado e escalonamento excessivo com PerfilEmbutimento. O PKT individual e
o build Autodesk não foram especificados. As correções H01 aguardam reteste,
conforme a [matriz da r7e](R7E_AUTODESK_SCENARIOS.md).

No retorno posterior da H02, o usuário confirmou a feature line
InicioEmbutimento nos dois modos. Ele pediu plataforma horizontal no modo
perfil e manutenção do afastamento padrão de 2 m no modo EG. A H03 aplica
essa regra e aguarda reteste. A confirmação da H02 permanece geral, sem hash
do exemplar individual ou build Autodesk.
