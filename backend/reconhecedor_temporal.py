"""Janela de reconhecimento temporal para modelo_sequencias.pkl.

Uma amostra de treino tem 24 quadros x 132 atributos, a 12 FPS (~2 s).
Este adaptador reamostra as leituras que chegam do navegador para esse formato.
Dados da webcam ficam apenas na memoria por sessao e nao sao gravados.

Versao 2 (modelo treinado pelo novo treinar_sequencias.py):
- maos ordenadas sem depender do rotulo Left/Right (preprocessamento.py);
- lacunas curtas de deteccao preenchidas;
- comeca a prever com ~1 s de historico, sem esperar 2 s completos;
- devolve sempre o melhor candidato e o top 3, mesmo abaixo do limiar.
Modelos antigos (RandomForest salvo direto no pickle) continuam funcionando,
mas sem essas melhorias: rode treinar_sequencias.py de novo.
"""
from collections import deque
from threading import Lock
import re
import time

import numpy as np

from preprocessamento import (
    FEATURES, PRESENCA, STEPS, caracteristicas, canonicalizar_quadro, preencher_lacunas,
)

FPS_TREINO = 12
JANELA_S = (STEPS - 1) / FPS_TREINO
MIN_JANELA_S = 1.0          # so modelos v2 (treinados com deslocamento no tempo)
LACUNA_MAX_S = 0.6          # sem leituras por mais que isso: recomeca a janela
MOVIMENTO_MIN = 0.10        # modelos antigos
MOVIMENTO_MIN_V2 = 0.04     # v2 ja conhece letras/sinais quase parados (e, i, l, y)


class ReconhecedorTemporal:
    def __init__(self, modelo, confianca_min=0.5):
        if isinstance(modelo, dict) and "modelo" in modelo:
            self.versao = int(modelo.get("versao", 2))
            self.modelo = modelo["modelo"]
        else:
            self.versao = 1
            self.modelo = modelo
        # Previsao de uma amostra por vez: threads extras so adicionam atraso.
        if hasattr(self.modelo, "n_jobs"):
            self.modelo.n_jobs = 1
        self.confianca_min = confianca_min
        self.historicos = {}
        self.ultimo_acesso = {}
        self.lock = Lock()

    # ------------------------------------------------------------------
    def reiniciar(self, sessao):
        with self.lock:
            if sessao in self.historicos:
                self.historicos[sessao].clear()

    def adicionar(self, sessao, pontos, permitir_parado=False):
        """Compatibilidade: devolve (resultado, progresso 0..24)."""
        detalhe = self.adicionar_detalhado(sessao, pontos, permitir_parado)
        return detalhe["resultado"], detalhe["progresso"]

    def adicionar_detalhado(self, sessao, pontos, permitir_parado=False):
        vazio = {"resultado": None, "progresso": 0, "candidato": None, "top": []}
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", sessao or ""):
            return vazio
        pontos = np.asarray(pontos, dtype=np.float32)
        if pontos.shape != (FEATURES,) or not np.all(np.isfinite(pontos)):
            return vazio
        if self.versao >= 2:
            pontos = canonicalizar_quadro(pontos)
        agora = time.monotonic()

        with self.lock:
            historico = self._historico(sessao, agora)
            if historico and agora - historico[-1][0] > LACUNA_MAX_S:
                historico.clear()
            if historico and agora - historico[-1][0] < 0.04:
                return {**vazio, "progresso": self._progresso(historico, agora)}
            historico.append((agora, pontos.copy()))
            timestamps = np.array([t for t, _ in historico], dtype=np.float64)
            valores = np.stack([p for _, p in historico], axis=0)

        duracao = agora - timestamps[0]
        minimo = MIN_JANELA_S if self.versao >= 2 else JANELA_S
        progresso = int(min(STEPS, round(duracao * FPS_TREINO) + 1))
        if len(timestamps) < 4 or duracao < minimo - 1e-6:
            return {**vazio, "progresso": progresso}

        frames = self._reamostrar(timestamps, valores, agora)
        if self.versao >= 2:
            frames = preencher_lacunas(frames)

        presenca = frames[:, list(PRESENCA)] > 0.5
        if np.count_nonzero(presenca.any(axis=1)) < STEPS // 3:
            return {**vazio, "progresso": progresso}

        # Movimento real dos pulsos (ignora a mao "aparecendo" do nada).
        movimento = 0.0
        for coluna, pres in ((63, presenca[:, 0]), (129, presenca[:, 1])):
            ambos = pres[1:] & pres[:-1]
            passos = np.linalg.norm(np.diff(frames[:, coluna:coluna + 2], axis=0), axis=1)
            movimento += float(np.sum(passos[ambos]))
        limite = MOVIMENTO_MIN_V2 if self.versao >= 2 else MOVIMENTO_MIN
        if movimento < limite and not permitir_parado:
            return {**vazio, "progresso": progresso}

        if self.versao >= 2:
            entrada = caracteristicas(frames).reshape(1, -1)
        else:
            deltas = np.diff(frames, axis=0, prepend=frames[:1])
            entrada = np.concatenate([frames, deltas], axis=1).reshape(1, -1)
        probabilidades = self.modelo.predict_proba(entrada)[0]
        ordem = np.argsort(probabilidades)[::-1][:3]
        top = [
            {"sinal": str(self.modelo.classes_[i]), "confianca": round(float(probabilidades[i]), 4)}
            for i in ordem
        ]
        candidato = top[0]
        resultado = None
        if candidato["sinal"].lower() != "desconhecido" and candidato["confianca"] >= self.confianca_min:
            resultado = candidato
        return {"resultado": resultado, "progresso": progresso, "candidato": candidato, "top": top}

    # ------------------------------------------------------------------
    def _historico(self, sessao, agora):
        # Nao mantenha dados de sessoes antigas na memoria indefinidamente.
        for chave in list(self.ultimo_acesso):
            if agora - self.ultimo_acesso[chave] > 15:
                self.historicos.pop(chave, None)
                self.ultimo_acesso.pop(chave, None)
        if sessao not in self.historicos:
            if len(self.historicos) >= 8:
                antiga = min(self.ultimo_acesso, key=self.ultimo_acesso.get)
                self.historicos.pop(antiga, None)
                self.ultimo_acesso.pop(antiga, None)
            self.historicos[sessao] = deque(maxlen=90)
        self.ultimo_acesso[sessao] = agora
        return self.historicos[sessao]

    @staticmethod
    def _progresso(historico, agora):
        if not historico:
            return 0
        return int(min(STEPS, round((agora - historico[0][0]) * FPS_TREINO) + 1))

    @staticmethod
    def _reamostrar(timestamps, valores, agora):
        """24 quadros a 12 FPS terminando agora (amostra mais proxima).

        A interpolacao linear antiga misturava coordenadas de uma mao com zeros
        quando ela aparecia/sumia; a amostra mais proxima evita esse artefato.
        Instantes antes do inicio do historico ficam vazios (sem maos), como nos
        exemplos deslocados usados no treino.
        """
        instantes = np.linspace(agora - JANELA_S, agora, STEPS)
        posicao = np.searchsorted(timestamps, instantes)
        anterior = np.clip(posicao - 1, 0, len(timestamps) - 1)
        seguinte = np.clip(posicao, 0, len(timestamps) - 1)
        escolha = np.where(
            np.abs(timestamps[seguinte] - instantes) < np.abs(instantes - timestamps[anterior]),
            seguinte, anterior,
        )
        frames = valores[escolha].astype(np.float32)
        frames[instantes < timestamps[0] - 0.5 / FPS_TREINO] = 0.0
        return frames