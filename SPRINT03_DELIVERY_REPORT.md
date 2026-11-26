# Sprint 03 — relatório de progresso técnico

Data: 2026-11-26. **Sprint 03 ainda não atende a todos os critérios de aceite.**

Implementado: leitura de Flowchart em grafo, arestas `StartNode`/`Next`/
`True`/`False`, diagnóstico de nomes duplicados, referências inexistentes,
nós inalcançáveis e ciclos; alteração lexical de uma `x:Reference` existente.
Os bytes fora da referência alterada são preservados.

Investigação de CreateAuxLink: dez ocorrências em
`Acostamento_Ombro_LD_4_Camadas_R21 5.pkt` e uma em `Sobrealtura.pkt`.
O modelo nativo usa `LinkNumber=ALn`; a factory agora preserva esse prefixo
ao alocar novo identificador. A clonagem de Sobrealtura foi verificada como
XML bem formado, sem teste no aplicativo.

Limitações principais: não foram implementados inserção de novos nós de fluxo,
clonagem de subgrafos, análise de disponibilidade por caminho nem metadados
visuais mínimos para nós novos. Portanto não foram gerados os dois PKTs piloto
solicitados. O gerador do Sprint 02 continua disponível; seus resultados de
homologação ainda não foram fornecidos.

Estados separados: validação estrutural dos exemplos existentes, conforme
Sprint 02; abertura no SAC **não testada**; funcionamento no Civil 3D
**não testado**. Nenhuma compatibilidade funcional é declarada.

Verificação: `py -m unittest discover -q` fora do sandbox local;
**39 testes em 12,814 s, OK**. O teste novo usa XAML sintético sem PKT
proprietário; a suíte anterior ainda depende de fixtures locais ignorados.
