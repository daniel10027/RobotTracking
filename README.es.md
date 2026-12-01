<div align="center">

# 🤖 RobotTracking

### Robot de trading automático para los índices sintéticos de Deriv

📈 📉 💹 📊 💰

[![Licencia](https://img.shields.io/badge/licencia-MIT-2ea44f.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Plataforma](https://img.shields.io/badge/plataforma-macOS-999999.svg?logo=apple&logoColor=white)](#instalación)
[![API](https://img.shields.io/badge/API-Deriv-FF444F.svg)](https://developers.deriv.com)
[![Estado](https://img.shields.io/badge/estado-experimental-orange.svg)](#advertencia)

[🇫🇷 Français](README.md)&nbsp;·&nbsp;[🇬🇧 English](README.en.md)&nbsp;·&nbsp;[🇩🇪 Deutsch](README.de.md)&nbsp;·&nbsp;🇪🇸 **Español**

</div>

---

Robot de trading automático para los índices sintéticos de **Deriv** (Volatility, Jump, Step,
Boom/Crash…), con un panel web local para controlar, supervisar y analizar los resultados en tiempo
real.

<p align="center">
  <img src="docs/images/dashboard.png" alt="Panel del robot" width="100%">
</p>

## Advertencia

> ⚠️ **Los índices sintéticos de Deriv se generan de forma aleatoria.** El precio de un segundo a
> otro no depende del pasado: ninguna estrategia ni indicador puede predecirlo de forma fiable.

- 📉 Un contrato ganador paga aproximadamente **+95 %** de la apuesta, uno perdedor cuesta **−100 %**.
  Por lo tanto, hay que ganar más del ~51,5 % de los contratos solo para no perder nada. En un
  mercado aleatorio, se gana el 50 %.
- 💸 **A largo plazo, el resultado esperado es una pérdida**, sea cual sea la estrategia utilizada.
- 🧪 Use solo dinero cuya pérdida total pueda aceptar. Pruebe primero en **modo demo** durante
  varios días antes de considerar el dinero real.
- 🎓 Este proyecto se proporciona con fines **educativos y experimentales** (estudio de estrategias
  de trading algorítmico, WebSocket, paneles en tiempo real). **No** es asesoramiento financiero y
  **no** es una máquina de hacer dinero.

## Índice

- 🚀 [Funcionalidades](#funcionalidades)
- 📸 [Capturas de pantalla](#capturas-de-pantalla)
- ⚙️ [Instalación](#instalación)
- 🔧 [Configuración](#configuración)
- 🕹️ [Uso](#uso)
- 🛡️ [Gestión del riesgo](#gestión-del-riesgo)
- 🧠 [Estrategias disponibles](#estrategias-disponibles)
- 🗂️ [Estructura del proyecto](#estructura-del-proyecto)
- 🩺 [Solución de problemas](#solución-de-problemas)
- 🤝 [Contribuir](#contribuir)
- 📄 [Licencia](#licencia)

## Funcionalidades

- 📡 **Conexión directa con la API de Deriv** (WebSocket oficial `api.derivws.com`), cuentas demo y
  real.
- 📊 **Panel web local** (http://127.0.0.1:8765): saldo, posiciones abiertas, historial de compras,
  curva de ganancias acumuladas, estadísticas, registro de actividad en vivo.
- 🌍 **Todos los mercados a la vez**: índices sintéticos rápidos (contratos por ticks) y mercados
  lentos (oro, forex, criptomonedas, índices bursátiles — contratos por minutos), con detección
  automática de los mercados abiertos y sus duraciones de contrato permitidas.
- 🧪 **Laboratorio de estrategias sin riesgo**: simulación en vivo y backtest sobre los últimos
  20 000 ticks, con un intervalo de confianza del 95 % sobre la tasa de acierto, para comparar cada
  estrategia con una compra al azar (el control).
- 🤖 **Modo Auto**: elige continuamente el par mercado + estrategia con la mejor ventaja simulada
  sobre su umbral de rentabilidad.
- 🛡️ **Gestión del riesgo integrada**: apuesta fija (sin martingala), pérdida diaria máxima,
  objetivo de ganancia, pérdidas consecutivas máximas, saldo mínimo, pausa entre operaciones,
  reanudación automática.
- 📄 **Exportación CSV** del historial de compras y comparación con el extracto oficial de Deriv.
- 🖱️ **Lanzamiento con un clic** en macOS mediante `lancer.command` (instala el entorno Python
  automáticamente).

## Capturas de pantalla

| Vista | Descripción |
|---|---|
| ![Panel](docs/images/dashboard.png) | Vista completa: saldo, control, mercados analizados, laboratorio de estrategias, historial y configuración. |

> 💡 Las capturas están en `docs/images/`. Para añadirlas o actualizarlas, consulte
> [Contribuir → Añadir capturas de pantalla de la interfaz](#añadir-capturas-de-pantalla-de-la-interfaz).

## Instalación

Requisitos: **macOS**, **Python 3.10+**.

```bash
git clone https://github.com/daniel10027/RobotTracking.git
cd RobotTracking
chmod +x lancer.command
./lancer.command
```

El script `lancer.command`:
1. crea un entorno virtual de Python (`.venv/`) en el primer arranque;
2. instala las dependencias (`requirements.txt`);
3. crea el archivo `.env` a partir de `modele-config.txt` y lo abre en TextEdit para que pegue sus
   tokens de API;
4. inicia el robot y abre el panel en su navegador.

Después, puede simplemente hacer doble clic en `lancer.command` en el Finder (clic derecho → Abrir
si macOS bloquea el archivo la primera vez).

## Configuración

El robot se configura mediante el archivo `.env` (copiado de `modele-config.txt`, **nunca
confirmado en git** — contiene sus tokens privados).

### 1. Crear una aplicación y tokens de Deriv

1. Inicie sesión en [developers.deriv.com](https://developers.deriv.com).
2. En **Dashboard**, registre una aplicación de tipo **PAT** y anote su **App ID**.
3. Siempre en **Dashboard → API tokens**, cree un **token de acceso personal (PAT)** con el permiso
   **trade**. Comienza con `pat_` — cópielo de inmediato, no se mostrará de nuevo.

> 🔒 Nunca comparta sus tokens de API. Deben permanecer únicamente en su archivo `.env` local.

### 2. Completar `.env`

```dotenv
DERIV_TOKEN_DEMO=pat_...      # su token de la cuenta demo
DERIV_TOKEN_REEL=             # déjelo vacío mientras prueba en demo
DERIV_APP_ID=12345            # su App ID
MODE=demo                     # demo o reel
SYMBOL=1HZ50V                 # mercado por defecto, o AUTO
```

Todas las variables disponibles (apuesta, límites de riesgo, estrategia, puerto…) están
documentadas y comentadas en [`modele-config.txt`](modele-config.txt).

## Uso

- ▶️ **Iniciar / Detener**: inicia o detiene las compras automáticas desde el panel. Un contrato ya
  comprado llega hasta su vencimiento.
- 🔄 **Demo / Real**: cambia de cuenta (el robot debe estar detenido para cambiar).
- 📍 **Posiciones abiertas**: contrato en curso, precio de entrada, precio actual, resultado en vivo.
- 📜 **Historial de compras**: pestaña *Robot* (compras del robot) y *Extracto Deriv* (extracto
  oficial de la cuenta). Exportación CSV disponible.
- 📈 **Curva de ganancias**: evolución acumulada de ganancias/pérdidas.
- 🗒️ **Registro**: conexiones, compras, resultados, paradas, con el tiempo de ejecución real (ms).

### Pasar a dinero real

Hágalo solo después de varios días de pruebas en demo, habiendo revisado honestamente los
resultados.

1. Indique `DERIV_TOKEN_REEL` en `.env` y reinicie el robot.
2. En el panel, haga clic en **Real**.
3. Haga clic en **Activar dinero real…** y escriba la frase de confirmación `JE PEUX TOUT PERDRE`
   ("puedo perderlo todo", en la interfaz).
4. Verifique su configuración de riesgo y haga clic en **Iniciar**.

Esta confirmación se solicita de nuevo cada vez que se inicia el robot, por seguridad.

## Gestión del riesgo

El robot se detiene automáticamente en cuanto se alcanza uno de estos límites (valores por defecto,
modificables en **Configuración**):

| Ajuste | Por defecto | Función |
|---|---|---|
| 💵 Apuesta por operación | 0,35 $ | Apuesta fija, mínimo de Deriv. Nunca aumenta tras una pérdida (sin martingala). |
| 📉 Pérdida máxima diaria | 1,50 $ | Se detiene si el día alcanza −1,50 $. |
| 📈 Objetivo de ganancia diaria | 1,00 $ | Se detiene si el día alcanza +1,00 $ (0 = desactivado). |
| 🔴 Pérdidas consecutivas máximas | 3 | Se detiene tras 3 pérdidas seguidas. |
| 🔢 Compras máximas por día | 30 | Limita el número total de compras. |
| 🧱 Saldo mínimo | 5,00 $ | No compra si el saldo bajaría de este umbral. |
| ⏱️ Pausa entre operaciones | 10 s | Evita encadenar compras demasiado rápido. |

La apuesta nunca puede superar el 10 % del saldo. Los contadores diarios persisten en `data/`:
reiniciar el robot no los reinicia.

## Estrategias disponibles

- 📈 **Tendencia**: compra en el sentido de un movimiento reciente claro.
- 📉 **Contratendencia**: lo contrario.
- 🧮 **RSI 14**, **Cruce de medias móviles (EMA 5/20)**.
- 🎲 **Cara o cruz**: compra al azar — sirve de **control** para juzgar si otra estrategia supera
  realmente al azar.
- 🤖 **Auto**: elige continuamente el par mercado + estrategia con la mejor ventaja simulada sobre
  su umbral de rentabilidad, entre todos los mercados abiertos.

El laboratorio del panel permite simular estas estrategias en vivo (sin comprar nada) o hacer
backtest sobre los últimos ticks, con un intervalo de confianza del 95 % sobre la tasa de acierto.

## Estructura del proyecto

```
.
├── bot.py                 # robot + servidor del panel (aiohttp)
├── strategies.py          # implementación de las estrategias de trading
├── static/
│   └── index.html         # interfaz del panel
├── modele-config.txt      # plantilla de configuración (copiada a .env en el primer arranque)
├── requirements.txt       # dependencias de Python
├── lancer.command         # lanzador de doble clic (macOS)
├── docs/images/           # capturas de pantalla usadas en este README
└── data/                  # historial de compras, configuración, estado (ignorado por git)
```

## Solución de problemas

| Mensaje | Solución |
|---|---|
| «Ningún token de API» | El token no está en `.env`, o el archivo no se guardó. |
| «Falta App ID» / «Invalid application» | Indique `DERIV_APP_ID` en `.env` y reinicie. |
| «Unauthorized» | Token inválido, eliminado, o sin el permiso *trade*. Cree uno nuevo. |
| «No hay cuenta demo para este token» | Cree/reactive su cuenta demo de Options en Deriv. |
| «Conexión imposible» | Verifique su conexión a internet; el robot reintenta automáticamente. |
| La página no se abre | Vaya a http://127.0.0.1:8765 (el Terminal debe permanecer abierto). |
| «Bloqueado: …» | Se alcanzó un límite de riesgo; se reinicia al día siguiente, o ajuste la configuración. |

## Contribuir

Las contribuciones son bienvenidas: corrección de errores, nuevas estrategias, mejoras del panel,
traducciones, documentación. 🙌

1. Haga **fork** del repositorio (botón **Fork** en GitHub) y clone su fork:
   ```bash
   git clone https://github.com/daniel10027/RobotTracking.git
   cd RobotTracking
   ```
2. Cree una rama dedicada a su cambio:
   ```bash
   git checkout -b mi-funcionalidad
   ```
3. Instale el proyecto (vea [Instalación](#instalación)) y pruebe su cambio **solo en modo demo**.
   Nunca confirme un token de API, un archivo `.env`, ni datos personales de trading (la carpeta
   `data/`, `data_robot.log`) — ya están excluidos por `.gitignore`.
4. Confirme con un mensaje claro y descriptivo:
   ```bash
   git commit -m "Añade la estrategia MACD"
   ```
5. Suba su rama y abra una **Pull Request** hacia `main`:
   ```bash
   git push origin mi-funcionalidad
   ```
   Describa en la PR: el problema resuelto o la funcionalidad añadida, cómo la probó (idealmente
   con una captura de pantalla si cambia la interfaz), y cualquier impacto en la gestión del riesgo.

### Buenas prácticas

- Mantenga las estrategias en `strategies.py`, independientes de la lógica de red de `bot.py`.
- Toda nueva estrategia debe poder simularse en el **laboratorio** (comparada con el control «cara
  o cruz») antes de poder usarse en compras reales.
- 🚫 Sin martingala ni ningún mecanismo que aumente la apuesta tras una pérdida.
- Respete el estilo existente: código comentado en francés, interfaz en francés (es un proyecto de
  base francófona; la documentación traducida describe el mismo comportamiento).

### Añadir capturas de pantalla de la interfaz

Las imágenes del README viven en `docs/images/`.

1. Inicie el robot (`./lancer.command`) en **modo demo**, abra http://127.0.0.1:8765.
2. Tome una captura de la página (pantalla completa o página completa del navegador).
3. Guarde el archivo en `docs/images/` con un nombre descriptivo en minúsculas y con guiones, por
   ejemplo `docs/images/laboratorio.png` o `docs/images/configuracion.png`.
4. Referencie la imagen en el README con sintaxis Markdown estándar:
   ```markdown
   ![Descripción de la captura](docs/images/laboratorio.png)
   ```
5. Evite capturar un saldo real, un número de cuenta completo u otro dato personal — una captura en
   cuenta demo es perfectamente válida.

### Reportar un error

Abra un [issue](https://github.com/daniel10027/RobotTracking/issues) indicando: qué hizo, qué
esperaba, qué ocurrió, y un fragmento del **Registro** del panel o de `data_robot.log` si es
relevante (eliminando cualquier token de API si lo hubiera, lo cual nunca debería ocurrir).

## Licencia

Distribuido bajo la **Licencia MIT** — vea [`LICENSE`](LICENSE). Este proyecto se proporciona sin
garantía, con fines educativos: úselo bajo su propio riesgo, vea la [Advertencia](#advertencia) más
arriba.

<div align="center">

---

Hecho con 🤖 y ☕ · [daniel10027/RobotTracking](https://github.com/daniel10027/RobotTracking)

</div>
