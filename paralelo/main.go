// Multiplicação de matrizes: versão paralela com MPI (gompi).
//
// Uso: mpirun -np P ./paralelo [-n 5000]
//
// Cada processo calcula um bloco de linhas de C. O rank 0 gera A e B,
// envia a cada processo o seu bloco de linhas de A e a matriz B inteira,
// e no fim recebe os blocos de C. As funções geraMatrizes, multiplica e
// verifica estão em matriz.go, copiadas sem alteração da versão sequencial.
package main

import (
	"flag"
	"fmt"

	mpi "github.com/mvneves/gompi"
)

// bloco devolve a primeira linha e o número de linhas do processo r.
// Os n%p primeiros processos recebem uma linha a mais.
func bloco(n, p, r int) (inicio, linhas int) {
	linhas = n / p
	inicio = r*linhas + min(r, n%p)
	if r < n%p {
		linhas++
	}
	return inicio, linhas
}

func main() {
	n := flag.Int("n", 5000, "dimensão das matrizes")
	flag.Parse()
	N := *n

	mpi.Init()
	defer mpi.Finalize()
	world := mpi.NewComm(true)
	rank := world.GetRank()
	size := world.GetSize()

	inicio, linhas := bloco(N, size, rank)
	A := make([]float64, linhas*N) // meu bloco de A
	B := make([]float64, N*N)
	C := make([]float64, linhas*N) // meu bloco de C

	// Geração: só o rank 0.
	world.Barrier()
	t0 := mpi.WTime()
	var Atotal []float64
	if rank == 0 {
		Atotal, B = geraMatrizes(N)
		A = Atotal[inicio*N : (inicio+linhas)*N]
	}
	world.Barrier()
	t1 := mpi.WTime()

	// Distribuição: rank 0 envia o bloco de A e a matriz B a cada processo.
	if rank == 0 {
		for r := 1; r < size; r++ {
			ini, lin := bloco(N, size, r)
			if lin > 0 {
				world.Send(Atotal[ini*N:(ini+lin)*N], r, 0)
			}
			world.Send(B, r, 1)
		}
	} else {
		if linhas > 0 {
			world.Recv(A, 0, 0)
		}
		world.Recv(B, 0, 1)
	}
	world.Barrier()
	t2 := mpi.WTime()

	// Cálculo: cada processo multiplica o seu bloco.
	multiplica(A, B, C, N)
	tCalc := mpi.WTime() - t2 // tempo de cálculo deste processo
	world.Barrier()
	t3 := mpi.WTime()

	// Coleta: rank 0 junta os blocos de C.
	var Ctotal []float64
	if rank == 0 {
		Ctotal = make([]float64, N*N)
		copy(Ctotal, C)
		for r := 1; r < size; r++ {
			ini, lin := bloco(N, size, r)
			if lin > 0 {
				world.Recv(Ctotal[ini*N:(ini+lin)*N], r, 2)
			}
		}
	} else if linhas > 0 {
		world.Send(C, 0, 2)
	}
	t4 := mpi.WTime()

	// Fora da região medida: rank 0 junta o tempo de cálculo de cada processo.
	if rank != 0 {
		world.Send([]float64{tCalc}, 0, 3)
		return
	}
	fmt.Printf("Paralelo: N=%d, processos=%d\n", N, size)
	fmt.Printf("Tempo de geração:       %.3f s\n", t1-t0)
	fmt.Printf("Tempo de distribuição:  %.3f s\n", t2-t1)
	fmt.Printf("Tempo de cálculo:       %.3f s\n", t3-t2)
	fmt.Printf("Tempo de coleta:        %.3f s\n", t4-t3)
	fmt.Printf("Tempo total:            %.3f s\n", t4-t0)
	fmt.Println("Tempo de cálculo por processo:")
	fmt.Printf("  rank %d: %.3f s\n", 0, tCalc)
	t := make([]float64, 1)
	for r := 1; r < size; r++ {
		world.Recv(t, r, 3)
		fmt.Printf("  rank %d: %.3f s\n", r, t[0])
	}
	verifica(Ctotal, N)
}
