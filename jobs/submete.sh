#!/bin/bash
# Submete os jobs de medição respeitando o limite de 2 jobs na fila por usuário.
# Rodar no frontend, de dentro de jobs/, deixando em segundo plano:
#   nohup ./submete.sh > submete.log 2>&1 &
# Para submeter só alguns:  ./submete.sh paralelo-1x8.job paralelo-2x4.job
JOBS=("$@")
if [ ${#JOBS[@]} -eq 0 ]; then
  JOBS=(sequencial.job paralelo-1x2.job paralelo-1x4.job paralelo-1x6.job
        paralelo-1x8.job paralelo-2x8.job paralelo-4x8.job paralelo-2x4.job
        paralelo-4x2.job paralelo-1x16.job paralelo-1x32.job)
fi
for j in "${JOBS[@]}"; do
  while [ "$(squeue -h -u "$USER" | wc -l)" -ge 2 ]; do sleep 60; done
  echo "$(date) $(sbatch "$j")  <- $j"
  sleep 5
done
echo "$(date) todos submetidos"
