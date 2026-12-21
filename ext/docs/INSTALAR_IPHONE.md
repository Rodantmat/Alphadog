# Instalar AlphaDog - Salud en tu iPhone (gratis, desde Windows)

La app es un envoltorio nativo (Capacitor) que abre la web viva
`https://alphadog-salud.rodolfoaamattos.workers.dev`. Cuando actualizamos la web, la app se actualiza sola;
solo hay que reinstalar el .ipa si cambia el envoltorio (iconos, permisos). No hay que pagar a Apple.

Limites de una cuenta gratis: la app caduca a los 7 dias (hay que volver a firmarla), maximo 3 apps firmadas a la vez
y 10 App IDs nuevos cada 7 dias.

## 1. Descargar el .ipa
1. Entra a https://github.com/Rodantmat/colombia-product-db/actions/workflows/ios-build.yml
2. Abre la ejecucion mas reciente en verde, baja hasta **Artifacts** y descarga **AlphaDog-unsigned-ipa** (es un .zip).
3. Descomprime el zip: dentro esta `AlphaDog-unsigned.ipa`. (Si no hay ejecucion reciente, pulsa **Run workflow** y espera ~10 minutos.)

## 2. Preparar Windows (una sola vez)
1. Instala **iTunes (version web de apple.com, NO la de Microsoft Store)**: https://www.apple.com/itunes/ -> "Other versions" -> Windows 64-bit.
2. Instala **iCloud para Windows de apple.com (NO el de Microsoft Store)** si Sideloadly lo pide.
3. Instala **Sideloadly**: https://sideloadly.io (version Windows).
4. Reinicia el PC.

## 3. Preparar el iPhone
1. Conecta el iPhone al PC con el cable; toca **Confiar en este ordenador** y pon tu codigo.
2. iPhone con iOS 16 o superior: **Ajustes > Privacidad y seguridad > Modo de desarrollador** -> activar -> el iPhone se reinicia -> confirmar "Activar".
   (Si la opcion no aparece, haz primero el paso 4 y vuelve a mirar.)

## 4. Firmar e instalar con Sideloadly
1. Abre Sideloadly con el iPhone conectado (debe aparecer arriba en "iDevice").
2. Arrastra `AlphaDog-unsigned.ipa` a la ventana.
3. Escribe tu **Apple ID** (el normal y gratis). Pulsa **Start**; pon la contrasena cuando Sideloadly la pida y el codigo de verificacion de 2 pasos si te lo pide.
   Usa un Apple ID secundario si no quieres usar el principal.
4. Espera a ver "Done".

## 5. Confiar en el perfil
iPhone: **Ajustes > General > VPN y gestion de dispositivos** -> toca tu correo bajo "App de desarrollador" -> **Confiar**.
Abre **AlphaDog** y acepta el permiso de camara ("Para escanear codigos de barras").

## 6. Cada 7 dias
La app deja de abrir al cumplirse 7 dias. Repite el paso 4 con el mismo .ipa y el mismo Apple ID (no se pierden datos;
no hace falta borrar la app). Recordatorio recomendado en el calendario cada 6 dias.

## Si algo falla
- Sideloadly no ve el iPhone: reinstala iTunes de apple.com, reinicia, abre iTunes con el iPhone conectado y pulsa Confiar.
- Error de "App ID limit": espera 7 dias o usa otro Apple ID.
- "Desarrollador no confiable": repite el paso 5.
- Alternativa: AltStore (AltServer en Windows) instala y renueva por Wi-Fi sin cable cada 7 dias.
