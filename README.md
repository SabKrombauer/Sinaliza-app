# Sinaliza — aplicativo completo

Repositório unificado do Sinaliza: aplicativo de estudos e tradução assistida
de Libras + API Python para reconhecimento de sinais com MediaPipe.

## Estrutura

- `frontend/`: Sinaliza React/TypeScript/Vite, câmera, tradutor, estudos e conta.
- `backend/`: FastAPI, MediaPipe, treinamento estático e por sequências de duas mãos.
- `preparar.ps1`: instala dependências do React e Python na máquina Windows.
- `copiar-modelos.ps1`: copia os modelos já treinados da pasta antiga DuoManos-git.
- `iniciar.ps1`: abre o backend e o frontend em duas janelas (um comando).

**O código está integrado, mas continuam existindo dois processos em execução**:
frontend (porta 3000) e backend local (porta 8000).

## Primeiro uso no Windows

Requisitos: Python 3.10+ com `py`, Node.js com `npm`, Git e webcam.
Abra o terminal PowerShell **na raiz deste repositório**.

1. Instale as dependências uma vez:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\preparar.ps1
   ```

2. Para **a máquina que já tem os arquivos antigos do DuoManos**, copie os
   modelos sem mover as gravações e sem publicá-las:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\copiar-modelos.ps1
   ```

   Por padrão o script procura a pasta `..\DuoManos-git`. Para outro lugar:
   `powershell -ExecutionPolicy Bypass -File .\copiar-modelos.ps1 -Origem "C:\caminho\DuoManos-git"`.

   Se quiser reunir **também os dados de coleta apenas no seu computador**,
   use `powershell -ExecutionPolicy Bypass -File .\copiar-modelos.ps1 -IncluirGravacoes`.
   Os arquivos ficam em `backend/sequencias/` e `backend/dados.csv` e
   continuam ignorados pelo Git, para não publicar dados das pessoas
   gravadas sem autorização.

3. **Para ativar as melhorias do modelo temporal v2**, copie as gravacoes
   para a nova pasta (as gravacoes continuam apenas no seu computador).
   Se estiver fazendo o primeiro setup, execute:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\copiar-modelos.ps1 -IncluirGravacoes
   cd backend
   & "..\.venv\Scripts\python.exe" treinar_sequencias.py
   cd ..
   ```

   O treinamento cria `backend/modelo_sequencias.pkl` com `versao: 2`.
   Se estiver apenas testando um Sinaliza sem dados de treino, esta etapa
   depende de receber as gravacoes de forma privada e com autorizacao.

4. Inicie tudo:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
   ```

5. Abra http://localhost:3000 no navegador. A câmera usa a API em
   http://127.0.0.1:8000; confira http://127.0.0.1:8000/saude.
   Para a integracao v2, confirme no JSON:
   `"aceita_pontos": true` e `"temporal_versao": 2`.

6. Encerre cada servidor com `Ctrl+C` na respectiva janela.

## Modelos de IA

`backend/api.py` procura os arquivos ao lado dele:

- `hand_landmarker.task`: detector MediaPipe, necessário para iniciar.
- `modelo_libras.pkl`: reconhecimento estático já treinado (opcional se
  modelo temporal existir).
- `modelo_sequencias.pkl`: reconhecimento temporal experimental (opcional,
  mas necessário para reconhecer movimentos).

Esses binários **não foram publicados nesta branch**. Eles devem ser copiados
da sua pasta `DuoManos-git` ou compartilhados separadamente por um meio
privado. Os arquivos `.pkl` só devem ser carregados se vierem de uma
fonte confiável, pois o formato pickle pode executar código. A coleta bruta
`sequencias/` também fica local; **não envie gravações de outras pessoas
sem consentimento**.

Se quiser continuar o treinamento, consulte
[`backend/SEQUENCIAS_LIBRAS.md`](backend/SEQUENCIAS_LIBRAS.md).

## Melhorias de reconhecimento (v2)

As melhorias integradas incluem:

- `POST /reconhecer_pontos`: o navegador manda pontos do MediaPipe, evitando
  decodificar cada frame na API; há fallback para `POST /reconhecer` por imagem.
- Acompanhamento de ate duas maos, reducao da confianca minima de deteccao,
  ordenacao espacial das maos e preenchimento de lacunas curtas.
- Inicio da classificacao temporal apos aproximadamente 1 segundo de historico,
  sujeito a desempenho do equipamento e a qualidade da amostra.
- Controle de confianca minima na tela da câmera (valor inicial de 50%) e
  confirmacao por votacao das ultimas leituras.
- Nova rotina `backend/treinar_sequencias.py`, com preprocessamento comum ao
  reconhecimento temporal e modelo ExtraTrees, que **precisa ser treinado
  localmente** para ativar a versao 2.

O modelo precisa de gravacoes reais e ainda pode confundir palavras: os
resultados de validacao com uma mesma pessoa nao garantem uso em outras pessoas.
Ajustar confianca para baixo aumenta tambem o risco de falsos positivos.

## Limitações atuais

A integração temporal ainda está em **fase experimental**; o classificador
pode confundir sinais e depende de amostras representativas e validação
com pessoas fluentes em Libras. O sistema não traduz livremente qualquer
conversa em Libras; o reconhecimento atual trabalha com um vocabulário
restrito. O aplicativo web precisa de permissão de câmera.

## Execução manual

Em dois terminais, na raiz:

```powershell
cd backend
& "..\.venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm run dev
```

A configuração de exemplo para frontend é
`frontend/.env.example`; o script preparar cria `frontend/.env.local`
com `VITE_LIBRAS_API_URL=http://127.0.0.1:8000`.

## Histórico

Os repositórios antigos continuam disponíveis e inalterados:
- [Sinaliza-app](https://github.com/SabKrombauer/Sinaliza-app)
- [DuoManos](https://github.com/SabKrombauer/appDuoManos)

Esta branch unificada é criada a partir do código de ambas as branches
`feat/integracao-sequencias-ao-vivo` e mantém o aplicativo React como
interface principal. O protótipo Expo antigo continua no repositório
DuoManos original para consulta, não é necessário para iniciar o Sinaliza.
