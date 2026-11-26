# Matriz de compatibilidade do PKT Engine 0.6.0

O pacote declara Python 3.11 ou superior e classifica explicitamente Python
3.11 a 3.14. Os ensaios abaixo usaram CPython em Linux x86-64, cada qual em
um ambiente virtual novo. O executável instalado foi chamado de fora do
checkout, sem PYTHONPATH. Cada ambiente resolveu as dependências, verificou
o schema instalado, compilou o ensaio pt-BR de três consultas e produziu o
mesmo SHA-256 do artefato.

| Python | Instalação e CLI pelo wheel | Unitários | Integrações executadas | Integrações puladas |
|---|---|---:|---:|---:|
| 3.11.18 | Passou | 59 | 8 | 8 |
| 3.12.16 | Passou | 59 | 8 | 8 |
| 3.13.18 | Passou | 59 | 8 | 8 |
| 3.14.10 | Passou | 59 | 8 | 8 |

Os resultados JSON ficam em `artifacts/sprint06_delivery/python-3.*-regression.json`
e `python-3.*-installed-validation.json`. As oito integrações puladas dependem
dos fixtures históricos ausentes. Resultados nesta matriz referem-se ao motor
Python. Windows e macOS não foram ensaiados nesta entrega. Versões futuras de
Python acima das listadas não foram testadas. A homologação Autodesk possui
[registro separado](AUTODESK_HOMOLOGATION.md).

## Reprodução

Instale o wheel em um novo venv e execute `pkt-engine --version`, `validate-spec`
com `--check-sources`, `generate` e `validate --deep`. Na árvore de código,
execute `python tools/run_regression.py`. Use `--require-all` para tratar fixture
ausente como falha do ambiente de integração.
