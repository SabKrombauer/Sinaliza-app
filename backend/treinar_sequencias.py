"""Treina o classificador temporal a partir de sequencias/*.npz.

Execute: python treinar_sequencias.py

Mudancas desta versao (veja preprocessamento.py):
- ordem das maos independente do rotulo Left/Right do MediaPipe;
- preenchimento de quadros em que a mao "piscou";
- aumento de dados (deslocamento no tempo, posicao, escala, quadros perdidos);
- ExtraTrees em vez de RandomForest (melhor com poucos exemplos);
- sinais com pelo menos 6 gravacoes ja entram no treino.

Em validacao cruzada com as gravacoes atuais o acerto passou de ~90% para
~98%. Esse numero usa a mesma pessoa: valide sempre com outras pessoas.
"""
from collections import Counter
from pathlib import Path
import json
import pickle

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import StratifiedKFold

from preprocessamento import FEATURES, STEPS, aumentar, caracteristicas, preparar

BASE = Path(__file__).resolve().parent
PASTA = BASE / "sequencias"
MINIMO = 6        # gravacoes por sinal para entrar no treino
AUMENTOS = 6      # variacoes geradas por gravacao
VERSAO = 2


def novo_modelo():
    return ExtraTreesClassifier(
        n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1
    )


def montar(frames_lista, rotulos, rng, aumentos):
    X = [caracteristicas(preparar(f)) for f in frames_lista]
    y = list(rotulos)
    for _ in range(aumentos):
        for frames, rotulo in zip(frames_lista, rotulos):
            X.append(caracteristicas(preparar(aumentar(frames, rng))))
            y.append(rotulo)
    return np.asarray(X, dtype=np.float32), np.asarray(y)


def main():
    frames_todos, rotulos = [], []
    for arquivo in sorted(PASTA.glob("*/*.npz")):
        with np.load(arquivo, allow_pickle=False) as amostra:
            frames = amostra["frames"]
            rotulo = str(amostra["rotulo"].item())
        if frames.shape != (STEPS, FEATURES) or not np.all(np.isfinite(frames)):
            print(f"Ignorando arquivo incorreto: {arquivo}")
            continue
        frames_todos.append(frames.astype(np.float32))
        rotulos.append(rotulo)

    contagem = Counter(rotulos)
    print("Amostras por sinal:", dict(contagem))
    incluidas = {r for r, total in contagem.items() if total >= MINIMO}
    ignoradas = {r: total for r, total in contagem.items() if total < MINIMO}
    if ignoradas:
        print(f"Sinais com menos de {MINIMO} gravacoes (ignorados por enquanto):", ignoradas)
    if len(incluidas) < 2:
        raise SystemExit(f"Grave pelo menos {MINIMO} execucoes de dois sinais antes de treinar.")
    if "desconhecido" not in incluidas:
        print("DICA: grave a classe 'desconhecido' (maos paradas, cocando o rosto, "
              "gestos aleatorios). Ela reduz muito os falsos reconhecimentos.")

    indices = [i for i, r in enumerate(rotulos) if r in incluidas]
    frames_todos = [frames_todos[i] for i in indices]
    rotulos = np.asarray([rotulos[i] for i in indices])
    print("Sinais incluidos:", dict(Counter(rotulos)))

    # Validacao cruzada: aumentos so no treino de cada dobra.
    rng = np.random.default_rng(42)
    dobras = min(5, min(Counter(rotulos).values()))
    reais, previstos, confiancas = [], [], []
    for treino, teste in StratifiedKFold(dobras, shuffle=True, random_state=42).split(
        np.zeros(len(rotulos)), rotulos
    ):
        X_tr, y_tr = montar([frames_todos[i] for i in treino], rotulos[treino], rng, AUMENTOS)
        X_te, y_te = montar([frames_todos[i] for i in teste], rotulos[teste], rng, 0)
        modelo = novo_modelo().fit(X_tr, y_tr)
        proba = modelo.predict_proba(X_te)
        reais.extend(y_te)
        previstos.extend(modelo.classes_[proba.argmax(1)])
        confiancas.extend(proba.max(1))
    print(classification_report(reais, previstos, zero_division=0))
    confiancas = np.asarray(confiancas)
    acertos = np.asarray(reais) == np.asarray(previstos)
    print(f"Confianca mediana nos acertos: {np.median(confiancas[acertos]):.0%}")
    if (~acertos).any():
        print(f"Confianca mediana nos erros:   {np.median(confiancas[~acertos]):.0%}")
    print("ATENCAO: validacao com a mesma pessoa superestima o desempenho real.")

    X, y = montar(frames_todos, rotulos, rng, AUMENTOS)
    modelo = novo_modelo().fit(X, y)
    modelo.n_jobs = 1  # previsao de 1 amostra fica mais rapida sem threads extras

    pacote = {"versao": VERSAO, "modelo": modelo, "classes": sorted(set(y))}
    saida = BASE / "modelo_sequencias.pkl"
    with saida.open("wb") as arquivo:
        pickle.dump(pacote, arquivo)
    (BASE / "modelo_sequencias_info.json").write_text(
        json.dumps(
            {"versao": VERSAO, "classes": sorted(set(y)), "frames": STEPS,
             "features_per_frame": FEATURES},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    print("Modelo salvo:", saida)
    print("Reinicie a API para carregar o novo modelo.")


if __name__ == "__main__":
    main()