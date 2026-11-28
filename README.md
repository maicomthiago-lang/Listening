# OuveTag

Identifica a música que está tocando, mostra título/artista/álbum, cria a pasta
no dispositivo e baixa áudio ou vídeo na qualidade escolhida (720p a 4K).

## Requisitos
- Python 3.14 ou 3.15, 64 bits (3.15 recomendado)
- ffmpeg no PATH (`sudo apt install ffmpeg` / `winget install ffmpeg`)
- Linux: PipeWire ou PulseAudio (captura pelo monitor de saída)
- Windows: WASAPI loopback
- macOS: BlackHole instalado

## Rodar
Linux/macOS:
    ./run.sh
Windows:
    run.bat

Abra http://127.0.0.1:8770

## PWA
No computador que executa o OuveTag, abra o endereço acima em um navegador compatível
e use a opção de instalar o aplicativo. A interface pode abrir com o shell em cache,
mas reconhecimento, captura de áudio e downloads precisam do servidor Python ativo.
Em Android/iOS, o botão de reconhecimento grava um trecho pelo microfone do celular e
envia o áudio ao backend; a escuta contínua fica desativada. O navegador exige HTTPS
para liberar o microfone em um endereço remoto. O backend atual não tem autenticação,
então não o exponha à internet antes de adicionar controle de acesso.

## App Android/iOS
A PWA e o app podem compartilhar a interface web. O app futuro precisará de permissões
nativas de microfone e de uma URL HTTPS para acessar o backend Python. A escuta contínua
em segundo plano depende de implementação nativa e das permissões de cada plataforma.

## Modos de escuta
- **Ouvir quando clicar** — só reconhece ao apertar "Ouvir agora" ou Espaço.
- **Escuta contínua** — varre o áudio a cada 11 s, com dedupe de 8 min.

## Pré-configuração
Nome da pasta, organização (única / por artista / por música), formato
(áudio ou vídeo) e qualidade (720p, 1080p, 1440p, 2160p). Com a criação
automática marcada, a pasta é criada e o download disparado já na identificação.

## YouTube Premium
1. Google Cloud Console → ative YouTube Data API v3 → credenciais OAuth (Web).
2. Redirect URI: `http://localhost:8770/api/youtube/callback`
3. Exporte `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET`.
4. Clique em "Conectar YouTube".
5. No app do YouTube, marque a playlist como download offline.

## Estrutura
## Aviso
O download usa fontes públicas (YouTube). O conteúdo baixado é para uso pessoal.
