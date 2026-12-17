# Mango AI Assistant (móvil)

App Tauri 2 con frontend React y TypeScript, orientada a Android. Se conecta al servidor local Mango (`src-server`) para chat y rutinas.

## Requisitos

- Node.js y npm
- [Requisitos de Tauri 2 para Android](https://v2.tauri.app/start/prerequisites/#configure-for-mobile-targets): Rust, Android Studio, SDK y variables `JAVA_HOME`, `ANDROID_HOME` y `NDK_HOME`
- Servidor Mango en marcha (por defecto `http://127.0.0.1:8000`)

## Instalación

Desde esta carpeta (`src_mobile/`):

```bash
npm install
```

La primera vez que vayas a compilar para Android:

```bash
npm run tauri android init
```

## Desarrollo en Android

Con el entorno Android configurado:

```bash
npm run tauri android dev
```

Esto arranca el frontend con Vite y despliega la app en un emulador o dispositivo conectado.

## Desarrollo en escritorio (opcional)

```bash
npm run tauri dev
```

## Configuración del servidor

En la app, el bloque **Servidor** permite cambiar y guardar la URL base del backend. El valor por defecto es `http://127.0.0.1:8000`. La preferencia se persiste en el dispositivo con el plugin `store` de Tauri.

`127.0.0.1` es el propio dispositivo. En `tauri dev` en el PC coincide con el servidor. En Android hay que cambiarla:

- Emulador: `http://10.0.2.2:8000` (alias del `127.0.0.1` del ordenador anfitrión).
- Dispositivo físico: la IP de LAN del PC, por ejemplo `http://192.168.1.10:8000`, y el servidor escuchando en todas las interfaces (`.venv/Scripts/python -m uvicorn main:app --host 0.0.0.0`).

## Estructura del frontend

- `src/pages/`: pantallas de conversación y rutinas; los hooks con la lógica de la conversación en `pages/conversation/`
- `src/api/`: clientes HTTP hacia `POST /chat` y el REST de rutinas (`chatClient`, `chatError`, `routinesClient`)
- `src/lib/`: URL del servidor (`serverConfig`), consentimiento del chat (`chatConsent`, `chatConsentGate`) y textos legales (`legalCopy`)
- `src/shared/`: tipos de la conversación y de las rutinas que usan las demás carpetas
- `src/components/`: navegación inferior, formulario de servidor, avisos legales y flujo de consentimiento en el chat
- `src/styles/`: `theme.css` importa un fichero por zona de la interfaz; tema oscuro Mango (`#000`, primario `#2563EB`, acentos `#22C55E` y `#FACC15`)

## Tests

Desde esta carpeta:

```bash
npm test
```

Vitest ejecuta pruebas unitarias junto a cada módulo (por ejemplo `src/api/chatClient.test.ts`, `src/lib/serverConfig.test.ts`, `src/lib/chatConsentGate.test.ts` y `src/lib/chatConsent.test.ts`).