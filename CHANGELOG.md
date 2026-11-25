# Changelog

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
