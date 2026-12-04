"""API local para testes de reconhecimento do DuoManos.

Execute: python -m uvicorn api:app --host 127.0.0.1 --port 8000
Nao exponha este servidor diretamente na internet.

Endpoints:
- POST /reconhecer_pontos (JSON, recomendado): o navegador ja roda o MediaPipe
  e envia so os 21 pontos de cada mao. E muito mais rapido que mandar imagens
  e usa o rastreamento continuo do navegador (detecta as duas maos com mais
  estabilidade).
- POST /reconhecer (imagem JPEG/PNG): modo antigo, continua funcionando.
"""
from pathlib import Path
from threading import Lock
from typing import List, Optional
import os
import pickle

import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from pydantic import BaseModel, Field

from coletar_sequencias import pontos_de_maos
from reconhecedor_temporal import ReconhecedorTemporal

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "modelo_libras.pkl"
LANDMARKER_PATH = BASE_DIR / "hand_landmarker.task"
TEMPORAL_MODEL_PATH = BASE_DIR / "modelo_sequencias.pkl"
MAX_BYTES = 5 * 1024 * 1024

if not LANDMARKER_PATH.is_file():
    raise RuntimeError("Copie hand_landmarker.task para a pasta ao lado de api.py.")
if not MODEL_PATH.is_file() and not TEMPORAL_MODEL_PATH.is_file():
    raise RuntimeError(
        "Nenhum modelo encontrado: copie modelo_libras.pkl ou execute treinar_sequencias.py "
        "para criar modelo_sequencias.pkl."
    )

# Arquivos pickle podem executar codigo ao carregar: carregue somente modelos seus.
modelo = None
if MODEL_PATH.is_file():
    with MODEL_PATH.open("rb") as arquivo:
        modelo = pickle.load(arquivo)
    if hasattr(modelo, "n_jobs"):
        modelo.n_jobs = 1  # 1 amostra por vez: threads extras so atrasam

reconhecedor_temporal = None
if TEMPORAL_MODEL_PATH.is_file():
    with TEMPORAL_MODEL_PATH.open("rb") as arquivo:
        reconhecedor_temporal = ReconhecedorTemporal(pickle.load(arquivo))
    if reconhecedor_temporal.versao < 2:
        print("AVISO: modelo_sequencias.pkl antigo. Rode 'python treinar_sequencias.py' "
              "para ativar as melhorias de reconhecimento e reinicie a API.")

# 0.7 descartava muitas maos (principalmente a segunda mao, mais distante ou
# de lado). 0.5 e o padrao do MediaPipe.
options = vision.HandLandmarkerOptions(
    base_options=python.BaseOptions(model_asset_buffer=LANDMARKER_PATH.read_bytes()),
    num_hands=2,
    min_hand_detection_confidence=0.5,
    min_hand_presence_confidence=0.5,
)
detector = vision.HandLandmarker.create_from_options(options)
detector_lock = Lock()

app = FastAPI(title="DuoManos - API local de Libras")
# Para desenvolvimento local: origens permitidas podem ser configuradas via CORS_ORIGINS.
origens = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:3000,http://127.0.0.1:3000",
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origem.strip() for origem in origens if origem.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def normalizar_duas_maos(maos):
    """Mesma ordem e normalizacao usadas em coleta_libras.py (modelo estatico).

    maos: lista de (lado, array 21x3).
    """
    mao_esq = np.zeros((21, 3))
    mao_dir = np.zeros((21, 3))
    for lado, pts in maos:
        pontos = np.asarray(pts, dtype=np.float64).reshape(21, 3).copy()
        pontos -= pontos[0]
        escala = np.max(np.abs(pontos))
        if escala > 0:
            pontos /= escala
        if lado == "Left":
            mao_esq = pontos
        else:
            mao_dir = pontos
    return np.concatenate((mao_esq.flatten(), mao_dir.flatten()))


def classificar(maos, sessao, reiniciar=False):
    """Logica comum aos dois endpoints. maos: lista de (lado, 21x3)."""
    detectadas = len(maos)
    sinal, confianca, modo = None, 0.0, "estatico"
    candidato, top = None, []

    if detectadas and modelo is not None:
        vetor = normalizar_duas_maos(maos).reshape(1, -1)
        proba = modelo.predict_proba(vetor)[0]  # uma chamada so (antes eram duas)
        indice = int(np.argmax(proba))
        rotulo = str(modelo.classes_[indice])
        if rotulo.lower() != "desconhecido":
            sinal, confianca = rotulo, float(proba[indice])
            candidato = {"sinal": sinal, "confianca": round(confianca, 4)}

    progresso = 0
    if reconhecedor_temporal is not None and sessao:
        if reiniciar:
            reconhecedor_temporal.reiniciar(sessao)
        detalhe = reconhecedor_temporal.adicionar_detalhado(
            sessao,
            pontos_de_maos(maos),
            permitir_parado=(modelo is None or (
                detectadas >= 2 and (sinal is None or confianca < 0.72)
            )),
        )
        progresso = detalhe["progresso"]
        previsao = detalhe["resultado"]
        if detalhe["candidato"] is not None:
            top = detalhe["top"]
            if previsao is not None or candidato is None:
                candidato = detalhe["candidato"]
        # Como antes, a sequencia tem prioridade quando passa do limiar.
        if previsao is not None:
            sinal = previsao["sinal"]
            confianca = previsao["confianca"]
            modo = "sequencia"

    return {
        "sinal": sinal,
        "confianca": round(confianca, 4),
        "candidato": candidato,
        "top": top,
        "maos_detectadas": detectadas,
        "modo": modo,
        "temporal_disponivel": reconhecedor_temporal is not None,
        "temporal_versao": reconhecedor_temporal.versao if reconhecedor_temporal else None,
        "progresso_temporal": progresso,
    }


@app.get("/saude")
def saude():
    return {
        "status": "ok",
        "modelo_estatico": modelo is not None,
        "modelo_temporal": reconhecedor_temporal is not None,
        "temporal_versao": reconhecedor_temporal.versao if reconhecedor_temporal else None,
        "aceita_pontos": True,
    }


class Mao(BaseModel):
    lado: str = Field(pattern="^(Left|Right)$")
    pontos: List[List[float]] = Field(min_length=21, max_length=21)


class PedidoPontos(BaseModel):
    sessao: str = Field(default="", max_length=80)
    maos: List[Mao] = Field(default_factory=list, max_length=2)
    reiniciar: bool = False


@app.post("/reconhecer_pontos")
def reconhecer_pontos(pedido: PedidoPontos):
    """Os pontos devem vir no mesmo referencial do Python: imagem ESPELHADA
    (x = 1 - x do video cru) e lado do MediaPipe invertido. O Sinaliza ja faz isso."""
    maos = []
    for mao in pedido.maos:
        pts = np.asarray(mao.pontos, dtype=np.float32)
        if pts.shape != (21, 3) or not np.all(np.isfinite(pts)):
            raise HTTPException(status_code=422, detail="Cada mao precisa de 21 pontos [x, y, z].")
        maos.append((mao.lado, pts))
    return classificar(maos, pedido.sessao, pedido.reiniciar)


@app.post("/reconhecer")
async def reconhecer(
    imagem: UploadFile = File(...),
    sessao: str = Form(""),
    reiniciar: bool = Form(False),
):
    if imagem.content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=415, detail="Envie uma imagem JPEG ou PNG.")

    dados = await imagem.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Imagem maior que 5 MB.")
    if not dados:
        raise HTTPException(status_code=400, detail="Imagem vazia.")

    frame = cv2.imdecode(np.frombuffer(dados, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Imagem invalida.")

    # A coleta e os testes existentes espelham o frame antes do MediaPipe.
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    imagem_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

    # O detector e compartilhado entre requisicoes; evitar acesso simultaneo.
    with detector_lock:
        resultado = detector.detect(imagem_mp)

    maos = [
        (resultado.handedness[i][0].category_name, [[p.x, p.y, p.z] for p in mao])
        for i, mao in enumerate(resultado.hand_landmarks)
    ]
    return classificar(maos, sessao, reiniciar)