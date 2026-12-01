# T2: versão paralela (MPI, gompi)

Compilar no frontend, com o ambiente da aula 19:

```bash
export PATH=/LADAPPs/Go/go-1.23.2/bin:/LADAPPs/OpenMPI/openmpi-4.1.1/bin:$PATH
export PKG_CONFIG_PATH=/LADAPPs/OpenMPI/openmpi-4.1.1/lib/pkgconfig
go mod tidy
go build -o paralelo .
```

Executar (dentro de um job):

```bash
mpirun -np 8 ./paralelo           # N = 5000
mpirun -np 3 ./paralelo -n 500    # teste
```

- `matriz.go`: `geraMatrizes`, `multiplica`, `verifica` e `semente`, copiados sem alteração da versão sequencial.
- `main.go`: divisão por blocos de linhas, distribuição (rank 0 envia o bloco de A e a matriz B a cada processo), coleta e medição de tempos.

Saída: tempo de cada fase (geração, distribuição, cálculo, coleta), tempo total,
tempo de cálculo de cada processo, e a mesma verificação da versão sequencial.
