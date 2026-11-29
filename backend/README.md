# Backend — DuoManos

Esta API Python e parte do projeto unificado Sinaliza.

* `api.py`: endpoint `POST /reconhecer` (imagem e sessao opcional)
  e `GET /saude`; suporta até duas mãos.
* `coleta_libras.py` / `treinar_modelo.py`: classificacao por quadro.
* `coletar_sequencias.py` / `treinar_sequencias.py`: classificação temporal
  experimental de 24 quadros, com até duas mãos.
* `reconhecedor_temporal.py`: histórico por sessão para inferência ao vivo.
* `test_reconhecedor_temporal.py`: testes sem câmera.

Para treino temporal, grave os dados dentro de `backend/sequencias/`
e execute os scripts a partir da pasta `backend`.

Os dados e binários locais não estão no GitHub por padrão:
`sequencias/`, `dados.csv`, `modelo_libras.pkl`,
`modelo_sequencias.pkl`, `hand_landmarker.task`.
Use o script na raiz `copiar-modelos.ps1` para copiar os modelos existentes,
sem publicar informações de pessoas na rede. A execução de arquivos pickle
não confiáveis pode executar código arbitrário.
