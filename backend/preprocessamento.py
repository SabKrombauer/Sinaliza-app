"""Pre-processamento compartilhado entre treino (treinar_sequencias.py) e API.

Problemas que este modulo corrige, medidos nas gravacoes de sequencias/:

1. Rotulo Left/Right instavel: o MediaPipe as vezes troca o lado da mesma mao
   entre quadros (ex.: "oi" tinha a mao no slot direito em ~9% dos quadros).
   Para o modelo isso parecia outra mao/outro sinal. Agora a ordem nao depende
   do rotulo: com uma mao ela vai sempre para o slot 0; com duas, a mao mais a
   direita da imagem espelhada vai para o slot 0 (a mesma convencao que o
   rotulo "Left" ja tinha na maioria das gravacoes).
2. Maos "piscando": em sinais de duas maos as duas so apareciam juntas em ~35%
   dos quadros. Lacunas curtas (ate MAX_LACUNA quadros) sao preenchidas por
   interpolacao entre o quadro anterior e o seguinte.

Formato de cada quadro (inalterado, compativel com as gravacoes antigas):
132 valores = 2 maos x (63 pontos relativos + pulso X,Y absoluto + presenca).
"""
import numpy as np

STEPS = 24
FEATURES = 132
POR_MAO = 66
PRESENCA = (65, 131)
MAX_LACUNA = 4  # ~330 ms a 12 quadros/s


def canonicalizar_quadro(quadro):
    """Ordena as maos de um quadro sem depender do rotulo Left/Right."""
    quadro = np.asarray(quadro, dtype=np.float32)
    maos = [quadro[0:POR_MAO], quadro[POR_MAO:FEATURES]]
    maos = [m for m in maos if m[65] > 0.5]
    if len(maos) == 2 and maos[0][63] < maos[1][63]:
        maos.reverse()
    saida = np.zeros(FEATURES, dtype=np.float32)
    for i, mao in enumerate(maos):
        saida[i * POR_MAO:(i + 1) * POR_MAO] = mao
    return saida


def canonicalizar(frames):
    frames = np.asarray(frames, dtype=np.float32)
    return np.stack([canonicalizar_quadro(q) for q in frames])


def preencher_lacunas(frames, max_lacuna=MAX_LACUNA):
    """Interpola maos que sumiram por poucos quadros entre duas deteccoes."""
    frames = np.array(frames, dtype=np.float32, copy=True)
    for inicio in (0, POR_MAO):
        presente = frames[:, inicio + 65] > 0.5
        indices = np.flatnonzero(presente)
        for a, b in zip(indices[:-1], indices[1:]):
            if 1 < b - a <= max_lacuna + 1:
                for t in range(a + 1, b):
                    peso = (t - a) / (b - a)
                    frames[t, inicio:inicio + POR_MAO] = (
                        (1 - peso) * frames[a, inicio:inicio + POR_MAO]
                        + peso * frames[b, inicio:inicio + POR_MAO]
                    )
                    frames[t, inicio + 65] = 1.0
    return frames


def preparar(frames):
    """Aplica canonicalizacao + preenchimento (usado no treino e na API)."""
    return preencher_lacunas(canonicalizar(frames))


def caracteristicas(frames):
    """Posicoes + deslocamentos entre quadros, achatados (24*132*2 valores)."""
    deltas = np.diff(frames, axis=0, prepend=frames[:1])
    return np.concatenate([frames, deltas], axis=1).reshape(-1).astype(np.float32)


def aumentar(frames, rng):
    """Gera uma variacao realista de uma gravacao para o treino.

    - desloca o sinal no tempo (o sinal nem sempre fica centralizado na janela
      ao vivo; isso permite reconhecer antes de completar 2 s de historico);
    - muda levemente a posicao do pulso e o tamanho da mao;
    - descarta alguns quadros aleatorios (simula falhas do detector).
    """
    saida = np.array(frames, dtype=np.float32, copy=True)
    k = int(rng.integers(-6, 9))
    vazio = np.zeros((abs(k), FEATURES), dtype=np.float32)
    if k > 0:
        saida = np.concatenate([vazio, saida[:-k]])
    elif k < 0:
        saida = np.concatenate([saida[-k:], vazio])
    deslocamento = rng.normal(0, 0.04, 2).astype(np.float32)
    for inicio in (0, POR_MAO):
        presente = saida[:, inicio + 65] > 0.5
        saida[presente, inicio + 63:inicio + 65] += deslocamento
        saida[presente, inicio:inicio + 63] *= np.float32(rng.uniform(0.92, 1.08))
    perdidos = rng.random(len(saida)) < 0.08
    saida[perdidos] = 0.0
    return saida