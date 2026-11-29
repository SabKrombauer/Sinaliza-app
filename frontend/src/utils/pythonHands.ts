import type { LandmarkPoint } from './librasClassifier';

/**
 * Proporção da webcam usada na coleta em Python (cv2.VideoCapture abre
 * 640x480 por padrão). O navegador pede 1280x720 (16:9): sem esta correção os
 * pontos ficavam "esticados" na horizontal em relação aos dados de treino.
 */
export const REFERENCE_ASPECT = 4 / 3;

export type PythonHand = { lado: 'Left' | 'Right'; pontos: number[][] };

type HandednessList = Array<Array<{ categoryName?: string }>> | undefined;

/**
 * Converte o resultado do MediaPipe do navegador (vídeo sem espelhar) para o
 * mesmo referencial da coleta em Python, que espelha a imagem antes de detectar:
 * - x espelhado (x = 1 - x);
 * - lado Left/Right invertido (espelhar a imagem inverte o rótulo do MediaPipe);
 * - recorte central para a proporção 4:3 da coleta.
 */
export function toPythonHands(
  landmarks: LandmarkPoint[][],
  handedness: HandednessList,
  videoWidth: number,
  videoHeight: number,
  referenceAspect = REFERENCE_ASPECT,
): PythonHand[] {
  const aspect = videoWidth > 0 && videoHeight > 0 ? videoWidth / videoHeight : referenceAspect;
  const sx = aspect > referenceAspect ? aspect / referenceAspect : 1;
  const sy = aspect < referenceAspect ? referenceAspect / aspect : 1;

  return landmarks.slice(0, 2).map((hand, index) => {
    const raw = handedness?.[index]?.[0]?.categoryName;
    const lado: PythonHand['lado'] = raw === 'Left' ? 'Right' : 'Left';
    return {
      lado,
      pontos: hand.map((p) => [
        0.5 - (p.x - 0.5) * sx,
        0.5 + (p.y - 0.5) * sy,
        (p.z ?? 0) * sx,
      ]),
    };
  });
}

/** Retângulo central 4:3 do vídeo, para o modo antigo que envia imagens. */
export function referenceCrop(videoWidth: number, videoHeight: number, referenceAspect = REFERENCE_ASPECT) {
  const aspect = videoWidth / videoHeight;
  if (aspect > referenceAspect) {
    const w = videoHeight * referenceAspect;
    return { sx: (videoWidth - w) / 2, sy: 0, sw: w, sh: videoHeight };
  }
  const h = videoWidth / referenceAspect;
  return { sx: 0, sy: (videoHeight - h) / 2, sw: videoWidth, sh: h };
}