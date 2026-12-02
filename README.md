# T2 — Multiplicação de matrizes com MPI em Go

```
sequencial/   versão sequencial fornecida (sem alteração)
paralelo/     versão paralela (main.go + matriz.go com as funções copiadas sem alteração)
jobs/         scripts sbatch (medições, teste de correção, hello/lscpu) e submete.sh
saidas/       arquivos .out dos jobs (gravados aqui pelo Slurm, NÃO editar)
analise/      analisa.py -> execucoes.csv, resumo.md, gráficos
relatorio/    relatório
```

## 1. Ambiente (frontend do Atlântica, como na aula 19)

```bash
export PATH=/LADAPPs/Go/go-1.23.2/bin:/LADAPPs/OpenMPI/openmpi-4.1.1/bin:$PATH
export PKG_CONFIG_PATH=/LADAPPs/OpenMPI/openmpi-4.1.1/lib/pkgconfig
```

## 2. Compilar (no frontend)

```bash
cd sequencial && go build -o sequencial . && cd ..
cd paralelo  && go mod tidy && go build -o paralelo . && cd ..
```

`go mod tidy` baixa o `github.com/mvneves/gompi` e cria o `go.sum`.

Para conferir que as funções usadas são idênticas às da versão sequencial:

```bash
diff <(sed -n '/^func geraMatrizes/,$p' sequencial/main.go) <(sed -n '/^func geraMatrizes/,$p' paralelo/matriz.go)
```

## 3. Executar

Sempre a partir de `jobs/` (os scripts usam caminhos relativos e gravam em `../saidas/`):

```bash
cd jobs
sbatch hello.job            # 01-hello em 2 nós + lscpu (precisa do lad-go-mpi em ~/lad-go-mpi, compilado com make)
sbatch teste-correcao.job   # confere verificação paralela == sequencial (N=7,500,1000; P=1..16). Não é medição.
nohup ./submete.sh > submete.log 2>&1 &   # todas as medições, respeitando o limite de 2 jobs na fila
```

Execução manual (teste rápido dentro de uma alocação): `mpirun -np 4 ../paralelo/paralelo -n 500`.

Configurações (todas com N = 5000, 10 repetições cada, nós exclusivos):

| Script | Nós × proc/nó | Séries |
|---|---|---|
| sequencial.job | 1 × 1 | referência |
| paralelo-1x2/1x4/1x6.job | 1 × 2/4/6 | escalabilidade |
| paralelo-1x8.job | 1 × 8 | escalabilidade, rede, proc/núcleo |
| paralelo-2x8/4x8.job | 2/4 × 8 | escalabilidade |
| paralelo-2x4/4x2.job | 2 × 4, 4 × 2 | rede |
| paralelo-1x16/1x32.job | 1 × 16/32 | proc/núcleo (`--oversubscribe` no 1×32) |

Mapeamento: `--map-by ppr:K:node` (K processos por nó); `--bind-to core` até 8 por nó,
`--bind-to hwthread` com 16 e `--bind-to none --oversubscribe` com 32.

## 4. Analisar

```bash
cd analise && python3 analisa.py      # lê ../saidas/*.out
cd ../relatorio && python3 figura_desequilibrio.py   # Figura 5 do relatório
```

Gera `execucoes.csv` (uma linha por execução: configuração, repetição, job, tempos),
`processos.csv` (tempo de cálculo de cada rank), `resumo.csv`/`resumo.md` (tabela do relatório)
e os gráficos `speedup.png`, `eficiencia.png`, `fases-rede.png`, `fases-processos.png`,
`calculo-por-processo.png`. Requer matplotlib (`pip install --user matplotlib`).

Experimento de confirmação (fora das medições oficiais, ver pergunta 6 do relatório):
`jobs/extra-1x8-no05.job` e `jobs/extra-1x4-no01.job` repetem o 1×8 e o 1×4 fixando o nó com
`#SBATCH -w`; as saídas são `saidas/nolento-1x8.*.out` e `saidas/norapido-1x4.*.out`. A afinidade
dos processos está em `saidas/report-bindings.txt` (`mpirun --report-bindings`).
