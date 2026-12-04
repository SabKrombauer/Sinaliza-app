"""Testes unitarios da janela temporal; nao usa webcam nem modelos reais."""
import unittest
from unittest.mock import patch

import numpy as np
from reconhecedor_temporal import ReconhecedorTemporal


class ModeloFalso:
    classes_ = np.array(["oi", "trabalhar"])

    def __init__(self):
        self.ultima_entrada = None

    def predict_proba(self, entrada):
        self.ultima_entrada = entrada
        return np.array([[0.92, 0.08]], dtype=float)


class TesteReconhecedorTemporal(unittest.TestCase):
    def test_reconhece_movimento_depois_de_dois_segundos(self):
        modelo = ModeloFalso()
        reconhecedor = ReconhecedorTemporal(modelo)
        resultados = []
        for i in range(28):
            pontos = np.zeros(132, dtype=np.float32)
            pontos[65] = 1.0
            pontos[63] = 0.4 + 0.13 * np.sin(i / 3)
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                resultados.append(reconhecedor.adicionar("camera-1", pontos))
        self.assertEqual(resultados[-1][0]["sinal"], "oi")
        self.assertEqual(modelo.ultima_entrada.shape, (1, 24 * 132 * 2))

    def test_pose_parada_nao_dispara_modelo_temporal(self):
        modelo = ModeloFalso()
        reconhecedor = ReconhecedorTemporal(modelo)
        for i in range(28):
            pontos = np.zeros(132, dtype=np.float32)
            pontos[65] = 1.0
            pontos[63] = 0.4
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                resultado, _ = reconhecedor.adicionar("camera-1", pontos)
        self.assertIsNone(resultado)
        self.assertIsNone(modelo.ultima_entrada)

    def test_duas_maos_estaticas_podem_ser_classificadas_quando_preciso(self):
        modelo = ModeloFalso()
        reconhecedor = ReconhecedorTemporal(modelo)
        for i in range(28):
            pontos = np.zeros(132, dtype=np.float32)
            pontos[65] = 1.0
            pontos[131] = 1.0
            pontos[63] = 0.4
            pontos[129] = 0.65
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                resultado, _ = reconhecedor.adicionar(
                    "camera-2", pontos, permitir_parado=True
                )
        self.assertEqual(resultado["sinal"], "oi")

    def test_sessoes_invalidas_sao_rejeitadas(self):
        resultado, progresso = ReconhecedorTemporal(ModeloFalso()).adicionar(
            "uma sessao com espacos", np.zeros(132, dtype=np.float32)
        )
        self.assertIsNone(resultado)
        self.assertEqual(progresso, 0)


class ModeloV2Falso(ModeloFalso):
    n_jobs = -1


def mao(x, y=0.5, lado_slot=0):
    pontos = np.zeros(132, dtype=np.float32)
    inicio = 66 * lado_slot
    pontos[inicio:inicio + 63] = np.linspace(-1, 1, 63)
    pontos[inicio + 63] = x
    pontos[inicio + 64] = y
    pontos[inicio + 65] = 1.0
    return pontos


class TesteVersao2(unittest.TestCase):
    def test_modelo_v2_reconhece_com_um_segundo(self):
        reconhecedor = ReconhecedorTemporal({"versao": 2, "modelo": ModeloV2Falso()})
        self.assertEqual(reconhecedor.modelo.n_jobs, 1)
        resultado = None
        for i in range(13):  # ~1 s a 12 FPS
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                resultado, _ = reconhecedor.adicionar("cam", mao(0.4 + 0.02 * i))
        self.assertEqual(resultado["sinal"], "oi")

    def test_rotulo_trocado_nao_muda_entrada(self):
        entradas = []
        for slot in (0, 1):
            modelo = ModeloV2Falso()
            reconhecedor = ReconhecedorTemporal({"versao": 2, "modelo": modelo})
            for i in range(26):
                with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                    reconhecedor.adicionar("cam", mao(0.4 + 0.02 * i, lado_slot=slot))
            entradas.append(modelo.ultima_entrada)
        np.testing.assert_allclose(entradas[0], entradas[1])

    def test_mao_que_pisca_e_preenchida(self):
        modelo = ModeloV2Falso()
        reconhecedor = ReconhecedorTemporal({"versao": 2, "modelo": modelo})
        for i in range(26):
            pontos = mao(0.4 + 0.02 * i) if i % 3 else np.zeros(132, dtype=np.float32)
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                reconhecedor.adicionar("cam", pontos)
        quadros = modelo.ultima_entrada.reshape(24, 264)[:, :132]
        self.assertTrue(np.all(quadros[2:, 65] == 1.0))

    def test_reiniciar_limpa_janela(self):
        reconhecedor = ReconhecedorTemporal({"versao": 2, "modelo": ModeloV2Falso()})
        for i in range(20):
            with patch("reconhecedor_temporal.time.monotonic", return_value=100 + i / 12):
                reconhecedor.adicionar("cam", mao(0.4 + 0.02 * i))
        reconhecedor.reiniciar("cam")
        with patch("reconhecedor_temporal.time.monotonic", return_value=102):
            resultado, progresso = reconhecedor.adicionar("cam", mao(0.5))
        self.assertIsNone(resultado)
        self.assertEqual(progresso, 1)


if __name__ == "__main__":
    unittest.main()