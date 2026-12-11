# Escalonamento de voluntários com regras explícitas

[English](README.md) | [Português brasileiro](README.pt-BR.md)

Este protótipo distribui voluntários entre funções musicais para um evento. Um motor de regras deriva restrições e custos de preferência, um modelo CP-SAT seleciona uma escala e um verificador separado confere as alocações com base nos fatos do domínio.

Este repositório apresenta um recorte do protótipo desenvolvido no trabalho de conclusão de curso de Caio Vilela da Rocha, um estudo de caso sobre escalonamento de voluntários de um grupo musical. A pesquisa avaliou retrospectivamente escalas históricas, com atributos reconstruídos. A versão pública contém apenas exemplos fictícios para demonstrar e testar o modelo; os dados e resultados empíricos do estudo não estão incluídos. Os exemplos são pequenos o suficiente para que seus custos esperados possam ser conferidos por enumeração.

## Execute um exemplo

Use Python 3.12. A partir deste diretório, no PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\volunteer-scheduler.exe solve examples/basic.json --output schedule.json
.\.venv\Scripts\volunteer-scheduler.exe verify examples/basic.json schedule.json
```

O comando de resolução informa estes valores, além das alocações e coberturas:

```text
Solver status: OPTIMAL
Cost: 0
Verification: PASS
```

O [guia de instalação](docs/installation.md), em inglês, explica a instalação do pacote e a execução como módulo. OR-Tools 9.14.6206 é uma dependência declarada, e o pacote inclui seu arquivo de regras. Após a instalação, `src` não precisa estar no caminho de importação. A [referência da CLI](docs/cli.md) descreve as opções e os códigos de saída. Para substituir arquivos de saída existentes, use `--force`.

## O que os exemplos demonstram

| Cenário | Estado esperado do solver | Custo ótimo | Comportamento |
| --- | --- | --- | --- |
| [Básico](examples/basic.json) | OPTIMAL | 0 | É possível atender às coberturas sem penalidade por preferência. |
| [Preferência](examples/preference.json) | OPTIMAL | 1 | B precisa cantar, apesar de preferir piano. |
| [Inviável](examples/infeasible.json) | INFEASIBLE | Sem solução | A indisponibilidade de um vocalista impede a cobertura vocal mínima. |
| [Vocal adicional](examples/extra-vocal.json) | OPTIMAL | 0 | Um terceiro vocalista elegível pode ser alocado sem acrescentar custo. |

A cobertura vocal exige no mínimo duas alocações. O modelo não minimiza o número de participantes nem estabelece um máximo de dois vocalistas; por isso, escalas com dois ou três podem empatar em custo zero. Uma [escala salva com três vocalistas](examples/results/extra-vocal-three.json) apresenta esse caso; o [guia dos exemplos](examples/README.md) explica como ela foi preparada. Outras soluções ótimas podem ter alocações diferentes.

Os exemplos também incluem uma escala alterada que mantém a declaração de sucesso de quem a produziu, mas falha na conferência porque um vocalista foi removido. `verify` recalcula a conformidade e o custo a partir das alocações. O comando não prova a otimalidade nem certifica uma declaração de inviabilidade salva no arquivo.

## Leitura da implementação

Comece por [application.py](src/volunteer_scheduler/application.py), que coordena a resolução e a conferência. Os identificadores internos mantêm os nomes originais em português; os campos públicos do JSON e a CLI estão em inglês. Os documentos técnicos indicados abaixo também estão em inglês.

| Pergunta | Onde consultar |
| --- | --- |
| Quais são as restrições e o objetivo? | [Modelo](docs/model.md) e [sete famílias de regras](docs/rules.md) |
| Como os fatos se tornam restrições? | [Arquitetura](docs/architecture.md) e [adaptador CP-SAT](src/volunteer_scheduler/core/modelo.py) |
| Por que adotar essas divisões e interfaces? | [Decisões de implementação](docs/decisions.md) |
| O que posso incluir em um cenário ou resultado? | [Contrato JSON](docs/json-format.md) |
| Como os exemplos salvos foram conferidos? | [Guia dos exemplos](examples/README.md) |

A [base de regras executável](src/volunteer_scheduler/config/rules.json) contém onze produções distribuídas em sete famílias de regras. A prioridade das regras controla a ordem dos disparos; as penalidades por preferência determinam o objetivo da otimização.

## Testes

A partir deste diretório, usando o ambiente instalado acima:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
.\.venv\Scripts\python.exe -m pip check
```

Os 62 testes cobrem encadeamento de regras, violações do domínio, contratos JSON, comportamento da CLI e comparação dos custos ótimos com enumeração de instâncias pequenas. A enumeração usa o verificador para filtrar escalas candidatas, portanto suas conclusões dependem dele. Testes separados exercitam as verificações de violações.

Os testes de CP-SAT exigem OR-Tools e não são ignorados quando a dependência está ausente. Testes em subprocessos conferem que a verificação funciona com os imports do solver e da inferência bloqueados. A suíte também passou contra um wheel instalado em ambiente virtual limpo, a partir de uma pasta contendo apenas testes e exemplos. A instalação a partir de uma cópia independente dos fontes foi conferida separadamente. A plataforma testada é Windows x64 com Python 3.12.14 e OR-Tools 9.14.6206.

## Escopo e relação com o TCC

O TCC avaliou escalas históricas sob atributos reconstruídos. Estes exemplos fictícios exercitam o comportamento do software; eles não reproduzem os resultados empíricos do estudo. Registros reais, dados pseudonimizados do estudo, mapeamentos de participantes e saídas das execuções da pesquisa ficam fora desta demonstração.

O modelo trata um evento por vez. Não implementa rodízio, equilíbrio entre eventos ou minimização do número de participantes. O custo conta alocações em funções não preferidas e não mede satisfação. Os exemplos não fornecem uma avaliação de desempenho em escala nem evidência de prontidão para uso operacional. O verificador separado compartilha os fatos de entrada e as definições do domínio com o fluxo de resolução; a concordância entre eles não demonstra que os requisitos estão completos.

## Autoria e assistência da IA

Eu propus a formulação CSP, defini as regras do domínio, o escopo e as limitações do projeto, escolhi a stack, defini a arquitetura do sistema e tomei as decisões de desenvolvimento. Usei IA como assistente de desenvolvimento para ajudar a implementar o código a partir dessa proposta e executar testes automatizados.

## Licença

O código-fonte, os testes e as regras executáveis são disponibilizados sob a [licença MIT](LICENSE).

O manuscrito do TCC, o artigo preparado para os anais da universidade e os nomes, logotipos e marcas institucionais não estão abrangidos por esta licença de software. Software e conjuntos de dados de terceiros mantêm seus próprios termos; esta licença não concede direitos para redistribuí-los.
