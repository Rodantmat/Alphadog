# AlphaDog - Salud: app nativa de iPhone (SwiftUI)

App real (no WebView): SwiftUI, iOS 16+, AVFoundation para el escáner. Código en `ext/ios-native/`, proyecto generado con XcodeGen (`project.yml`).

## Construir
Workflow `cpdb-ios-native` (workflow_dispatch, macos-latest). Orden: generar proyecto -> pruebas unitarias + UI en simulador (capturas) -> SOLO si pasan: compilar sin firmar y empaquetar `AlphaDog-native-unsigned.ipa`.
Artefactos: `ios-native-screenshots` (capturas + xcresult) y `AlphaDog-native-unsigned-ipa`.

## Instalar (Windows, sin Mac, sin cuenta de pago)
1. Instala iTunes y iCloud (versiones de Apple, no de Microsoft Store) y Sideloadly.
2. Descarga el artefacto `.ipa`, conecta el iPhone, abre Sideloadly, arrastra el .ipa, pon tu Apple ID gratis, Start.
3. iPhone: Ajustes > General > VPN y gestión de dispositivos > confiar en tu Apple ID. Activa Modo desarrollador (Ajustes > Privacidad y seguridad).
4. La firma gratis dura 7 días: hay que re-firmar con Sideloadly cada semana (los datos de la app se conservan).

## Qué se actualiza solo y qué no
- Todo el puntaje, alternativas, precios, sellos y textos de producto vienen del servidor en vivo: se actualizan sin reinstalar. La app NO tiene lógica de puntaje.
- `GET /api/app-config` (ext/app/src/app_config.json, cache pública 5 min) trae solo DATOS: textos por idioma que sustituyen a los de la app, mapa de nombres de tiendas, flags (`showAlternatives`, `authEnabled=false`), `min_app_version`, `banner` por idioma y los EANs de ejemplo. La app guarda la última copia buena y la usa sin conexión. Apple prohíbe descargar código ejecutable: esto es configuración, no código.
- Solo hay que re-firmar/reinstalar cuando cambia el código nativo de Swift. Si `min_app_version` supera la versión instalada, la app muestra el aviso "reinstala con Sideloadly".
- Ajustes muestra versión/build y la "última actualización de datos" (campo `updated_at` de la config).

## Pruebas (simulador, antes del .ipa)
- Unitarias: GTIN, decodificación de una respuesta guardada (`fixtures/arequipe.json`), nombres de tiendas, config remota, y la lógica de linterna (`ScanLogic`): linterna apagada y sesión detenida al decodificar, al salir de la vista, al pasar a segundo plano y al desactivar.
- UI (XCUITest): intro, "Probar con un ejemplo" (EAN 7702001082131 contra la API real), resultado y scroll, búsqueda "leche", ajustes, onboarding, historial, flujo escáner con `-simulateScan 7702001082131`, texto XL de accesibilidad + modo oscuro, inglés.
- La cámara no existe en el simulador: el escáner está detrás del protocolo `CameraBackend`; la prueba real de cámara y linterna se hace en el iPhone.

## Funciones
Escáner EAN-13/EAN-8/UPC-E con linterna (siempre se apaga al leer / salir / segundo plano), resultado (anillo de puntaje, banda, alertas personales vía `/fit`, sellos, lo bueno y lo malo, precio con nombres de tienda legibles, dónde encontrarlo, mejores opciones, tabla nutricional, ingredientes y aditivos, INVIMA, reportar), búsqueda, historial y favoritos (en el dispositivo), perfil (alergias, intolerancias, dietas, condiciones con consentimiento de salud), idioma es-CO/en/pt/fr, tema, Dynamic Type, "borrar mis datos", caché offline de los últimos resultados. Sin inicio de sesión.

## Paridad con la web (resultado)
Panel "¿Por qué este puntaje?" (`why` del servidor, con fuentes), insignia de confianza, sello de edulcorantes octagonal, sin secciones de comida (sellos, bueno/malo, tabla, aditivos) en productos que no son comida, y "No se califica". Las pruebas de UI usan respuestas guardadas (`fixtures/why_food|care_shampoo|not_rated|unrated_food.json`, generadas con `buildProductResponse`) vía `UITEST_PRODUCT`, solo en compilación Debug.

"¿Por qué sí/no es para ti?" (una línea por filtro del perfil) y "Lista" (listas con nombre, pestaña Listas en Historial). En comida de mascotas no se aplica el perfil. `fixtures/real_*.json` son productos reales de cpdb pasados por `buildProductResponse`; los prueban `ext/app/test/real_products.test.js` y `RealProductTests.swift`.

## Huecos conocidos
- Servidor/datos (vistos con productos reales): el dominio `other` se evalúa como alimento (un juguete pide tabla nutricional); `quantity` casi siempre vacía; hay lociones marcadas como alimento e "ingredientes" que son texto publicitario.
- Exportar datos, notificaciones push, escaneo desde foto. Las alternativas dependen del servidor (`/api/alternatives`).
