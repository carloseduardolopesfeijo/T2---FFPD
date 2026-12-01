# T2 — Multiplicação de matrizes com MPI em Go

```
sequencial/   versão sequencial fornecida (sem alteração)
paralelo/     versão paralela (main.go + matriz.go com as funções copiadas sem alteração)
jobs/         scripts sbatch (medições, teste de correção, hello/lscpu) e submete.sh
saidas/       arquivos .out dos jobs (gravados aqui pelo Slurm, NÃO editar)
analise/      analisa.py -> execucoes.csv, resumo.md, gráficos
relatorio/    relatório
```

## Status (o que já foi feito e o que falta)

Enunciado: `t2-processamento-paralelo.pdf` (Moodle). Feito até agora (com Claude Code):

- [x] **Versão paralela** (`paralelo/`): blocos de linhas (os `N % P` primeiros processos ficam
      com 1 linha a mais); rank 0 gera A e B, envia a cada processo o seu bloco de A e a B inteira
      (Send/Recv, o gompi não tem Bcast/Scatter), cada um chama `multiplica`, rank 0 recebe os
      blocos de C e chama `verifica`. Barreira entre as fases; imprime geração, distribuição,
      cálculo, coleta, total e o tempo de cálculo de cada rank.
      `matriz.go` = funções da sequencial copiadas sem alteração (conferido com diff).
- [x] **Scripts dos jobs** (`jobs/`): as 10 configurações + sequencial, `hello.job`
      (01-hello em 2 nós + lscpu), `teste-correcao.job` e `submete.sh` (limite de 2 jobs na fila).
- [x] **Análise** (`analise/analisa.py`): CSV por execução, tabela, speedup/eficiência/Amdahl, gráficos.
- [x] **Relatório** (`relatorio/relatorio.md`): descrição da versão paralela, seção de uso de IA
      e referências escritas; números e respostas marcados como _preencher_.

**Ainda NÃO testado**: o código nunca foi compilado (o PC onde foi escrito não tinha Go/MPI/Python).

Próximos passos:

1. Copiar o repositório para o cluster (`git clone`), configurar o ambiente (seção 1) e compilar (seção 2).
   Se der erro de compilação, corrigir antes de tudo.
2. Clonar e compilar o `lad-go-mpi` em `~/lad-go-mpi` e rodar `sbatch hello.job`.
3. `sbatch teste-correcao.job` → todas as linhas devem ser `OK` (`Falhas: 0`).
4. `nohup ./submete.sh > submete.log 2>&1 &` (todas as medições; demora por causa da fila).
5. Trazer os `.out` de `saidas/` (sem editar), rodar `analise/analisa.py`.
6. Preencher o relatório com os números de `analise/resumo.md` e os gráficos, responder as
   perguntas, preencher nomes/conta do LAD, gerar o PDF (4 a 6 páginas) e montar o .zip de entrega.

Observações:
- Se o `mpirun` recusar `--bind-to core`/`hwthread`, trocar por `--bind-to none` e registrar no relatório.
- Como o rank 0 envia B (200 MB) a cada processo em sequência, a distribuição cresce com P
  (esperado no 1×32 e no 4×8) — usar isso nas perguntas 1 e 3.
- Os caminhos `/LADAPPs/...` vêm do README do lad-go-mpi; conferir com a aula 19.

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
Se o mpirun recusar algum binding no cluster, trocar por `--bind-to none` e registrar no relatório.

## 4. Analisar

```bash
cd analise && python3 analisa.py      # lê ../saidas/*.out
```

Gera `execucoes.csv` (uma linha por execução: configuração, repetição, job, tempos),
`processos.csv` (tempo de cálculo de cada rank), `resumo.csv`/`resumo.md` (tabela do relatório)
e os gráficos `speedup.png`, `eficiencia.png`, `fases-rede.png`, `fases-processos.png`,
`calculo-por-processo.png`. Requer matplotlib (`pip install --user matplotlib`).
