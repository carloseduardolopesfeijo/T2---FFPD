# T2 — Processamento Paralelo com MPI
FPPD (98713-04) — Multiplicação de matrizes C = A × B, N = 5000

**Integrantes:** _preencher_
**Conta(s) do LAD usada(s) nos experimentos:** _preencher_

> Esqueleto do relatório. Os trechos marcados com _preencher_ dependem das medições:
> copiar os números de `analise/resumo.md` e inserir os gráficos de `analise/*.png`.
> Nenhum número deve ser escrito sem que exista o arquivo `.out` correspondente.

## 1. Ambiente

Cluster Atlântica, Go 1.23.2, OpenMPI 4.1.1, pacote `github.com/mvneves/gompi` v0.4.0.
Nó de computação (saída do `lscpu` em `saidas/hello.<job>.out`): _modelo do processador,
2 × ? soquetes, 8 núcleos físicos, 16 threads, caches L1/L2/L3, memória_.
O exemplo `01-hello` foi executado em 2 nós (mesmo arquivo).

## 2. Versão paralela

**Divisão do trabalho.** Decomposição por blocos de linhas: o processo *r* calcula as linhas
de C correspondentes a um bloco contíguo de linhas de A. Com N linhas e P processos, cada
processo recebe ⌊N/P⌋ linhas e os N mod P primeiros recebem uma linha a mais, de modo que
a diferença entre o maior e o menor bloco é no máximo uma linha (5000 linhas: com P = 6, por
exemplo, os ranks 0–1 calculam 834 linhas e os ranks 2–5, 833). O rank 0 também calcula o
seu bloco. Cada processo chama `multiplica` (sem alteração) com o seu bloco de A, a matriz B
inteira e o seu bloco de C; como cada linha de C é calculada exatamente com as mesmas operações
e na mesma ordem que na versão sequencial, o resultado é bit a bit idêntico, e o rank 0 imprime
a mesma verificação (`verifica`, sem alteração). O programa funciona com qualquer P, inclusive
P que não divide N e P > N (processos sem linhas não enviam nem recebem blocos).

**Comunicação** (somente `Send`/`Recv` ponto a ponto, únicas operações do gompi):

- *Distribuição de A* (scatter manual): o rank 0 envia a cada processo apenas o seu bloco de
  linhas, uma mensagem por processo (≈ 200 MB / P cada).
- *Distribuição de B*: todos precisam de B inteira (200 MB); o rank 0 envia uma cópia a cada
  processo, em sequência (P − 1 mensagens de 200 MB).
- *Coleta de C* (gather manual): cada processo envia o seu bloco ao rank 0, que o recebe
  diretamente na posição final de C.

**Medição dos tempos** (`mpi.WTime`, i.e. `MPI_Wtime`). Uma barreira antes e depois de cada fase
delimita as fases, de modo que cada fase termina quando o processo mais lento a termina e todas
as fases são medidas no mesmo relógio (o do rank 0):

| Fase | Intervalo |
|---|---|
| geração | barreira → rank 0 gera A e B → barreira |
| distribuição | envio dos blocos de A e de B → barreira |
| cálculo | `multiplica` local → barreira (= tempo do processo mais lento) |
| coleta | envio dos blocos de C ao rank 0 até o rank 0 receber o último |
| total | início da geração até o fim da coleta, no rank 0 (último a terminar) |

Além disso, cada processo mede o seu próprio tempo de cálculo (só a chamada `multiplica`, sem barreira);
esses valores são enviados ao rank 0 *depois* do fim da região
medida e impressos, um por processo. Na versão sequencial, a geração e a multiplicação são
medidas pelo próprio programa fornecido.

## 3. Experimentos

Todas as execuções por `sbatch` com `--exclusive`, 10 repetições por configuração, N = 5000.
Scripts em `jobs/`, saídas sem edição em `saidas/` (`<nome>.<jobid>.out`), uma linha por
execução em `analise/execucoes.csv`. Mapeamento com `--map-by ppr:K:node`; `--bind-to core`
até 8 processos por nó, `--bind-to hwthread` com 16 e `--oversubscribe --bind-to none` com 32.

**Tabela 1.** _colar a tabela de `analise/resumo.md`_ (nós, processos, tempo total mediana/mín/máx,
speedup e eficiência em relação à versão sequencial).

**Figura 1.** Speedup (log-log) com speedup ideal e teto de Amdahl — `speedup.png`.
**Figura 2.** Eficiência — `eficiencia.png`.
**Figura 3.** Tempo por fase, série de rede — `fases-rede.png`.
**Figura 4.** Tempo por fase, série de processos por núcleo — `fases-processos.png`.
(Opcional) **Figura 5.** Tempo de cálculo por processo — `calculo-por-processo.png`.

## 4. Análise

Fração sequencial: f = t_geração / t_total da versão sequencial (medianas). A geração das
matrizes é a parte que só o rank 0 executa; o teto de Amdahl é S(p) = 1 / (f + (1 − f)/p),
com assíntota 1/f.

1. **Fração sequencial e teto.** f = _preencher_, teto 1/f = _preencher_. Comparar S medido com
   S(p) de Amdahl para cada p. A distância vem de custos que Amdahl não modela: a distribuição
   (≈ 200 MB de B para cada processo + A) e a coleta (≈ 200 MB de C), que *crescem* com p,
   além das barreiras e do desequilíbrio. _Quantificar com a Tabela de fases._
2. **Menor tempo / melhor eficiência / sweet spot.** _preencher a partir da Tabela 1._
3. **Série de rede (1×8, 2×4, 4×2).** _Indicar em que fases aparece a diferença (esperado:
   distribuição e coleta, que passam a cruzar a rede; o cálculo deveria variar pouco)._ Outro
   complicador além da rede: _p. ex. contenção de memória/cache compartilhados entre processos do
   mesmo nó (com 8 processos em 1 nó todos disputam a mesma L3 e a banda de memória; com 4×2 cada
   processo tem mais cache e banda), NUMA/afinidade, e o fato de que cada processo guarda uma cópia
   inteira de B — conferir com os tempos de cálculo medidos._
4. **Processos por núcleo (1×8, 1×16, 1×32).** _Comparar as fases. Com 16 processos, dois
   processos dividem cada núcleo físico (Hyper-Threading): o laço interno é limitado por
   unidades de ponto flutuante e banda de memória, recursos que as duas threads compartilham.
   Com 32 há mais processos que threads de hardware: o SO alterna processos (troca de contexto,
   perda de cache) e a distribuição/coleta crescem com p. Responder com os números._
5. **Equilíbrio do cálculo.** _Usar a tabela de desequilíbrio de `resumo.md` e a Figura 5. Os blocos
   diferem no máximo em 1 linha, então diferenças maiores vêm de outras causas (processos no
   mesmo núcleo/HT, contenção de memória, NUMA, ruído do SO). Efeito: a fase de cálculo dura o
   tempo do mais lento, então o desequilíbrio aumenta o tempo total._
6. **Resultados inesperados.** _Verificar speedup > p (superlinear: blocos menores de A/C cabem
   melhor na cache), speedup acima do teto de Amdahl, e repetições com grande variação (comparar
   mín/máx; olhar o nó em `Nós:` do arquivo e as fases da repetição)._

## 5. Uso de IA

Foi utilizada a ferramenta **Claude Code** (Anthropic, modelo Claude Opus) nas seguintes etapas:

- **Implementação:** geração da versão paralela (`paralelo/main.go`): divisão por blocos de
  linhas, envio de B a cada processo com Send/Recv, coleta e medição de tempos por fase e por
  processo, a partir do enunciado e do código sequencial fornecido. _Descrever o que o grupo
  revisou, testou ou modificou._
- **Scripts:** geração dos scripts sbatch (`jobs/`), do teste de correção e do script de submissão
  que respeita o limite de 2 jobs na fila.
- **Análise e gráficos:** geração do script `analise/analisa.py`, que extrai os tempos dos `.out`,
  monta os CSVs, a tabela e os gráficos. Os números do relatório saem desse script aplicado às
  saídas reais dos jobs.
- **Relatório:** esqueleto deste relatório e descrição da versão paralela. _Indicar quais respostas
  da análise foram escritas pelo grupo e quais tiveram ajuda._

A configuração do ambiente, a conexão ao cluster, a execução dos jobs e a coleta das medições
foram feitas pelo grupo.

## 6. Referências

- Enunciado do T2 e versão sequencial fornecida (Moodle).
- Aulas 17, 18 e 19 de FPPD.
- github.com/mvneves/lad-go-mpi (exemplos de Go com MPI e setup do ambiente).
- github.com/mvneves/gompi (API: `Send`, `Recv`, `Barrier`, `WTime`).
- lad-pucrs.github.io/docs (documentação do LAD).
- OpenMPI 4.1 — opções `--map-by`, `--bind-to`, `--oversubscribe` do `mpirun`.
