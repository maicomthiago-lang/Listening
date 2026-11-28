# OuveTag

OuveTag identifica músicas com o microfone ou um arquivo de áudio e guarda os resultados no dispositivo.

## PWA e Android

- A PWA instala no navegador e guarda o histórico local em IndexedDB.
- O APK usa Capacitor 8 e `@capacitor-community/sqlite`. O plugin e o código SQLite fazem parte do app; o banco gravável é criado no primeiro uso no armazenamento privado do Android (`data/data/<appId>/databases`). Não se coloca um banco mutável dentro do arquivo APK.
- Reconhecimento continua sendo feito pelo backend Python publicado em HTTPS. O APK aponta para `https://listening-wheat.vercel.app`; altere `API_BASE` em `static/app.js` para outro backend antes do build.
- O APK/PWA precisam de internet para reconhecimento. O histórico local continua acessível sem rede.

## Rodar o backend

Requer Python 3.14 de 64 bits e FFmpeg disponível no PATH. Inicie com `run.bat` (Windows) ou `./run.sh` (Linux/macOS) e abra `http://127.0.0.1:8770`.

Em computador, a captura contínua usa PortAudio/sounddevice. Essa dependência é carregada apenas quando o modo contínuo é acionado, para o backend serverless não falhar ao iniciar. Em celular, o navegador grava o microfone e envia WAV mono de 16 kHz ao backend.

## Build Android

Requer Node.js 22+, Android Studio e Android SDK. No primeiro build:

```powershell
npm install
npm run build
npm run android:add
npx cap sync android
npm run android:open
```

Depois, para atualizar o app nativo com mudanças web, execute `npm run android:sync`. Gere e assine o APK/AAB pelo Android Studio. A validação deste repositório sem Android SDK só consegue confirmar o build web e a integração JavaScript; precisa de emulador ou aparelho para validar plugin SQLite, microfone e empacotamento nativo.

## Vercel e persistência

A Vercel permite gravação apenas em `/tmp`, que é temporário. O banco SQLite local do backend serve para desenvolvimento; para persistir dados do servidor, configure `DATABASE_URL` ou `POSTGRES_URL` com PostgreSQL (por exemplo, integração Neon). O histórico do dispositivo é independente: SQLite dentro do app Android e IndexedDB na PWA.

Os downloads feitos por `yt-dlp` gravam no sistema de arquivos do servidor. Esse fluxo precisa de um servidor com armazenamento persistente para entregar arquivos ao dispositivo; o botão atual não valida uma gravação local no Android. Não use a pasta `/tmp` da Vercel como destino permanente.

## Validação local

```powershell
py -3.14 -m unittest discover -s tests -v
py -3.14 -m compileall -q app tests
npm run build
npm run test:storage
```
