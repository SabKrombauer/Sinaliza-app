import test from 'node:test';
import assert from 'node:assert/strict';
import { referenceCrop, toPythonHands } from './pythonHands';

const hand = (x: number) => Array.from({ length: 21 }, () => ({ x, y: 0.5, z: 0.01 }));

test('espelha x e inverte o lado como o Python faz', () => {
  const [mao] = toPythonHands([hand(0.2)], [[{ categoryName: 'Left' }]], 640, 480);
  assert.equal(mao.lado, 'Right');
  assert.ok(Math.abs(mao.pontos[0][0] - 0.8) < 1e-9);
});

test('video 16:9 e recortado para 4:3 (centro nao muda, bordas abrem)', () => {
  const [centro, borda] = toPythonHands([hand(0.5), hand(0.7)], undefined, 1280, 720);
  assert.ok(Math.abs(centro.pontos[0][0] - 0.5) < 1e-9);
  // 0.2 de distancia do centro em 16:9 vira 0.2 * (16/9)/(4/3) em 4:3
  assert.ok(Math.abs(borda.pontos[0][0] - (0.5 - 0.2 * (16 / 9) / (4 / 3))) < 1e-9);
});

test('recorte central 4:3 para o modo de imagem', () => {
  assert.deepEqual(referenceCrop(1280, 720), { sx: 160, sy: 0, sw: 960, sh: 720 });
});