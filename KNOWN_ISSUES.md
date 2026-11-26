# Limitações e pendências — 0.1.0

## Sprint 05

- A aplicação r7e precisa do `SoloReforcado_Aterro.pkt` com o hash do roadmap.
  A referência numérica independente e os ensaios do motor estão descritos
  no relatório do Sprint 05.
- A compilação mantém DLLs existentes. O carregamento e a recompilação dos
  novos PKTs, as variantes de serialização e a disponibilidade em execução
  dependem de ensaios no Autodesk.
- O schema v1 exige exemplares observados, seletores ordinais e espelhos
  conhecidos para declarações. A análise estática não compila expressões VB.

## Sprint 03

- A edição experimental requer arestas com propriedades explícitas e
  exemplares de metadados visuais. A clonagem cobre regiões inline de entrada
  única com junção comum. A apresentação permanece pendente de ensaio no SAC.
- A análise de caminho cobre definições e usos reconhecidos estaticamente. Uma
  referência declarada sem disponibilidade demonstrada recebe diagnóstico
  distinto de uma referência inexistente. A validade geométrica depende da
  execução no Autodesk.
- As DLLs das bases dos pilotos foram preservadas. A sincronização com o XAML
  editado depende de teste de abertura, salvamento e reabertura no SAC.
- Os PKTs experimentais do Sprint 02 continuam sem resultado de homologação
  fornecido pelo usuário.

## Sprint 02

- Os três PKTs do Sprint 02 não continham modelo confiável de `CreateAuxLink`.
  A clonagem experimental usa as ocorrências nativas registradas no Sprint 03.
- Inserção só em `Sequence`; conexões e metadados de layout de FlowStep,
  FlowDecision e Flowchart exigem a edição de grafo do Sprint 03.
- O primeiro CreatePoint da base do solo reforçado não traz tipos de todos os
  argumentos observados; sua clonagem foi recusada. Há exemplo alternativo da
  barragem gerado para homologação.
- A alocação de IDs cobre atributos explícitos conhecidos, não todas as
  referências internas possíveis de atividades futuras. Revisar cada exemplar
  gerado no SAC antes de incorporar a projeto.
- Os testes existentes dependem de PKTs locais ignorados pelo Git. Em checkout
  limpo, disponibilizar os exemplares autorizados nos caminhos de fixtures.

1. **Sem teste Autodesk nesta entrega.** SAC e Civil 3D permanecem `not_tested`,
   inclusive para round-trips e para a edição demonstrativa. A referência da
   barragem tem confirmação histórica no plugin, mas isso não certifica o motor.
2. **Validação inicial, sem esquema SAC completo.** A análise verifica referências
   XAML explícitas, tipos de destinos de algumas arestas de fluxo, declarações,
   prefixos de tipos e referências geométricas literais conhecidas. Não compila VB,
   avalia expressões, prova ordem/disponibilidade por caminho ou fechamento de shapes.
3. **IDs geométricos repetidos.** Os três exemplos têm reutilização de IDs.
   `GEOMETRY_ID_REUSED` é aviso: ramos alternativos podem explicar essas ocorrências.
   Não presumir erro nem provar exclusividade a partir desse aviso.
4. **Escopos.** Variáveis usam o dono da coleção `.Variables`; referências XAML
   usam o `Activity` envolvente. Templates e outros namescopes especiais não têm
   resolução completa; são sinalizados quando reconhecidos. Reflexão .NET não é usada.
5. **Cobertura geométrica.** Inventariados CreatePoint/CreateAuxPoint/AuxIntersection,
   CreateLink/LinkIntersection/StripSurfaceActivity, autolinks e CreateShape observados.
   Referências calculadas em expressões e saídas de atividades ainda não catalogadas
   exigem análise adicional. Contagens são ocorrências estáticas, não quantitativos.
6. **Edição UTF-8 restrita.** UTF-16 é inspecionado sobre buffer UTF-8 auxiliar e
   preservado no round-trip, mas não editado. Outros encodings são recusados na
   inspeção XML; bytes opacos podem ser reempacotados pela API de pacote. Nenhum
   elemento novo, atributo novo ou Flowchart novo é criado.
7. **Patches entre revisões.** Caminhos ordinais e valores anteriores não substituem
   um identificador persistente. Reinspecionar a versão exata antes de editar;
   conferir SHA-256 do manifesto ao aplicar planos versionados.
8. **Metadados e DLLs.** Não há sincronização automática entre default XAML, ATC,
   EMD, PVD e código compilado. Alterar uma propriedade não valida sua compatibilidade
   com Positioning/argumentos. Catálogo registra combinações observadas, sem inventar
   combinações nem tratá-las como validação universal.
9. **ZIP externo.** Recompressão pode mudar bytes, flags e tamanhos externos.
   O contrato garante bytes internos não alterados, ordem, comentários e metadados
   testados; não garante assinatura ZIP nem equivalência binária externa. Publicação
   usa hard link temporário: filesystems sem esse suporte são recusados, sem fallback
   de sobrescrita. Extração cria diretório novo e remove sua saída parcial em erro;
   não é publicação atômica de uma árvore.
10. **Limites de recursos.** Padrões: ZIP 256 MiB, 2.048 membros, membro 64 MiB,
    total descomprimido 256 MiB, razão 1.000, XML com profundidade 256 e 200 mil nós.
    Pacotes legítimos maiores podem exigir ajuste via API. Relatórios completos podem
    ser grandes (inventário da barragem: cerca de 10 MB).
11. **Portabilidade.** Testado em Windows 11 com Python 3.14.5. O projeto declara
    Python >=3.11, mas a matriz 3.11–3.13 e outros sistemas ainda não foi executada.
    A instalação opcional via pip não faz parte da evidência; execução pelo checkout
    e por módulo foi testada. Temporários dos testes exigiram execução fora do sandbox
    desta sessão por bloqueio de permissões; não houve falha remanescente da suíte.
12. **r7e.** A base atual é o `SoloReforcado_Aterro.pkt` fornecido pelo usuário.
    Não foi inferido um número r7e a partir do nome genérico. A futura revisão r7e
    precisa ser vinculada explicitamente ao hash da base e a um plano de alterações.
