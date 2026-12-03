# Referência de serialização nativa e aplicação r7e

## Práticas reutilizáveis dos Sprints 01 a 06

- Inventarie os membros do ZIP e identifique XAML, ATC, CFG e componentes
  compilados. Guarde o hash de cada fonte. Preserve membros fora do escopo.
- Use modelos de atividade observados. Nomes, slots posicionais,
  propriedades com argumentos, tipos e namespaces variam por atividade.
  Use CreateAuxLink e pontos auxiliares para sondas que não devem virar
  geometria de corredor.
- Converta cada alteração em operação do JSON Schema v1. Use
  `replace_native_activity` da mesma classe, atualize Mark Points pelo
  ponto de destino e remapeie identificadores quando clonar.
- Organize o Flowchart depois de fechar a topologia. A organização trata
  metadados de visualização e conectores ortogonais. Compare invariantes
  da lógica antes e depois.
- Separe referências inexistentes de disponibilidade não demonstrada em
  algum caminho. Valide decisões, inicializações, convergências e fallback.
- Localize somente apresentação observada e sincronize os espelhos
  suportados. Identificadores internos, VB e códigos geométricos ficam
  separados da tradução.
- Registre diferenças entre XAML e componentes compilados. A validação
  estrutural não comprova sincronização ou execução Autodesk. Use ensaios
  por hash, versão, modo e target.

## Caso real r7e H01 a H09

A r7e é referência de aplicação, com regras de engenharia fora do
motor. A documentação histórica e o aceite por revisão estão no
relatório R7E_DELIVERY_REPORT.md do projeto.

- H01–H02 consolidaram a prioridade de targets, a contagem de blocos e
  a emissão do Point Code InicioEmbutimento em P72 para a feature line.
  O Mark Point é um mecanismo distinto do Point Code.
- H03–H05 separaram a plataforma da emissão de P72 no modo perfil.
  A contingência de largura fixa podia ultrapassar a superfície.
  Em modo perfil a plataforma fica horizontal e requer encontro com EG.
- H06 consultou SlopeToSurface a 0% nos dois sentidos nativos e usou um
  deslocamento auxiliar para reconhecer o lado externo. A plataforma com
  target de elevação foi confirmada no Civil 3D.
- H07 ligou as decisões dos blocos ao resultado da busca atual, evitando
  APs herdados indisponíveis. Em modo somente EG, a busca usa Delta X on
  Surface a partir de cada face, com 2 m por padrão, e para na primeira
  interseção válida.
- H08 usou AlturaMuro no fallback e vinculou a construção à contagem
  calculada de blocos. H09 convergiu os três modos antes do P72,
  que registra InicioEmbutimento mesmo sem plataforma.
- O limite de 30 blocos pode restringir o embutimento perto do máximo.
  O aceite Autodesk é limitado aos cenários informados, por revisão.

O PKT H09 entregue tem SHA-256
`f99fef466332a428f7f3c6b82b1458794a878780640d158de5b2d5d341e05d20`.
Para reproduzir a r7e, obtenha a base e os modelos por acesso autorizado.
Esta referência não acompanha arquivos corporativos adicionais.
