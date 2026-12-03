# Changelog

## 0.7.0 — 2026-11-26

- Inclui extensões nativas até a r7e H09 e mantém o contrato JSON Schema v1.
- Adiciona comandos de catálogo e localização de PKTs à CLI do motor.
- Adiciona o adaptador `pkt-assistant` com oito operações, limites de
  execução e restrição ao workspace autorizado.
- Integra instruções e referências ao Subassembly Assistant privado 0.1.12.

## Aplicação real r7e — 2026-11-26

- Encerrados os Sprints 05 e 06 no escopo ensaiado. A H09 fecha a
  aplicação real r7e com InicioEmbutimento confirmado em altura fixa
  no Civil 3D.
- Gerados e verificados os experimentais de 3 e 30 degraus na base recuperada.
- Adicionados agrupamento e guardas nativas, fallback explícito, edição
  controlada de atividades e análise ordenada de sequência.
- Registradas as diferenças estruturais e a matriz de homologação Autodesk.

- Na H05, o perfil de elevação define P72 e InicioEmbutimento mesmo sem
  encontro com EG. A plataforma exige uma interseção horizontal externa.
- A edição nativa passou a mover atividades para depois de um ponto que
  já pertence a uma Sequence, preservando a sequência existente.

## 0.6.0 experimental — 2026-11-26

- Distribuição independente, matriz CPython 3.11–3.14 e contrato CLI/JSON v1.
- Auditoria `validate --deep`, diagnósticos JSON, regressão consolidada e
  medições de grafos com 30, 100 e 300 decisões.
- Localização com pt-BR e en-US, espelhos nativos e dois ensaios pt-BR
  estruturalmente verificados.
- Registro de homologação por arquivo e tipo de ensaio. Aplicação r7e ainda
  aguarda o PKT-base exato.

## Sprint 05 experimental — 2026-11-26

- Adicionado schema v1 e compilador nativo com os comandos `validate-spec`
  e `generate`, hashes, proveniência e diagnóstico por caminho.
- Adicionadas repetições, decisões, primeira solução válida, fallback,
  consultas e interseções por modelos e declaração controlada de símbolos.
- Gerados dois PKTs de ensaio com 3 e 30 consultas. Registrada a confirmação
  geral do usuário para os PKTs do Sprint 04. Aplicação à r7e bloqueada pela
  ausência do PKT-base exato.

## Sprint 04 experimental — 2026-11-26

- Adicionado o comando `layout` para organização hierárquica integral ou
  localizada e roteamento ortogonal com detecção de conflitos.
- A edição lexical preserva os bytes fora dos metadados visuais. Foram gerados
  três PKTs experimentais e evidências SVG antes/depois, incluindo o sintético
  de 30 decisões progressivas.
- Separados os testes unitários dos testes de integração com arquivos locais.
  Registradas as versões de origem, a preservação das DLLs e as pendências
  Autodesk e da base exata da r7e.

## Sprint 03 parcial — 2026-11-26

- Localizadas 11 ocorrências reais de CreateAuxLink em dois PKTs; clonagem
  experimental aloca `ALn`.
- Adicionada leitura de Flowchart em grafo e reconexão conservadora de
  `x:Reference` existente, com diagnósticos básicos.

## 0.2.0 experimental — 2026-11-25

- Git inicializado com commit-base do Sprint 01 sem PKTs proprietários.
- Adicionados modelos reais, factory conservadora, IDs e proveniência.
- Adicionada inserção lexical em Sequence e descritores Flowchart somente leitura.
- Gerados exemplos locais para homologação; estados SAC/Civil 3D não testados.
- Catálogo atualizado com suporte experimental e lacunas.

## 0.1.0 — 2026-11-25

- Criado motor Python modular independente, CLI e launcher sem instalação.
- Implementados snapshot ZIP, extração segura, reempacotamento sem sobrescrita e
  verificação byte a byte dos membros internos.
- Implementados índice XML com posições, namespaces e escopos, patches restritos
  com precondições e pós-condições, inventário e comparação estrutural.
- Acrescentadas validações iniciais de referências, IDs, declarações, prefixos e
  relações ATC/arquivo; estados Autodesk separados.
- Incorporados três exemplares reais com manifesto SHA-256, incluindo o último
  solo reforçado fornecido pelo usuário; originais preservados.
- Criados catálogo observado e gerador reproduzível de evidências.
- Corrigidos durante testes/revisão: normalização de paths ZIP, permissões ZIP
  zeradas, saídas de StripSurfaceActivity, símbolos geométricos em IsValid,
  bindings de namespaces na comparação, encoding XML com espaços, classificação
  de If.True e proteção de IDs em atributos/property-elements.
