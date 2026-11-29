/**
 * Confirma palavras a partir das previsões da API Python.
 *
 * Antes: exigia N previsões IGUAIS e SEGUIDAS, todas acima de 72%. Como o
 * modelo com muitos sinais costuma dar 55–75% mesmo acertando, uma única
 * leitura um pouco abaixo zerava a contagem e o texto não aparecia.
 *
 * Agora: votação nas últimas `windowSize` leituras. Uma palavra é confirmada
 * quando recebe `confirmations` votos acima de `confidenceMin` nessa janela,
 * mesmo com uma leitura duvidosa no meio. O limiar pode ser ajustado ao vivo.
 */
export class LiveSignGate {
  private window: Array<string | null> = [];
  private missed = 0;
  private lastEmitted = '';
  private lastAt = 0;

  constructor(
    private confirmations = 2,
    private confidenceMin = 0.5,
    private repeatDelayMs = 1200,
    private windowSize = 4,
  ) {}

  setConfidenceMin(value: number) {
    this.confidenceMin = Math.min(0.99, Math.max(0.05, value));
  }

  getConfidenceMin() {
    return this.confidenceMin;
  }

  push(label: string | null, confidence: number, now = Date.now()): string | null {
    const next = confidence >= this.confidenceMin ? (label || '').trim().toUpperCase() : '';
    if (!next || next === 'DESCONHECIDO') {
      this.missed++;
      this.window = [...this.window, null].slice(-this.windowSize);
      if (this.missed >= 2) {
        // Pausa entre sinais: começa do zero e permite repetir a mesma palavra.
        this.window = [];
        this.lastEmitted = '';
      }
      return null;
    }
    this.missed = 0;
    this.window = [...this.window, next].slice(-this.windowSize);

    const votes = this.window.filter((item) => item === next).length;
    if (votes < this.confirmations) return null;
    if (next === this.lastEmitted && now - this.lastAt < this.repeatDelayMs) return null;
    // A mesma configuração mantida não deve gerar palavras duplicadas;
    // para repetir o mesmo sinal, faça uma pausa (mãos fora ou paradas).
    if (next === this.lastEmitted) return null;
    this.lastEmitted = next;
    this.lastAt = now;
    this.window = [];
    return next;
  }

  reset() {
    this.window = [];
    this.missed = 0;
    this.lastEmitted = '';
    this.lastAt = 0;
  }
}