#!/usr/bin/env bash
# Ajusta el proyecto iOS generado por `cap add ios`: permisos, icono, orientación.
set -euo pipefail
cd "$(dirname "$0")"
PLIST=ios/App/App/Info.plist
pb() { /usr/libexec/PlistBuddy -c "$1" "$PLIST" 2>/dev/null || true; }
pb "Delete :NSCameraUsageDescription"
pb "Add :NSCameraUsageDescription string Para escanear códigos de barras"
pb "Delete :NSPhotoLibraryUsageDescription"
pb "Add :NSPhotoLibraryUsageDescription string Para leer el código de barras desde una foto"
pb "Delete :NSMicrophoneUsageDescription"
pb "Add :NSMicrophoneUsageDescription string Requerido por el sistema para la cámara"
pb "Delete :CFBundleDisplayName"
pb "Add :CFBundleDisplayName string AlphaDog"
pb "Delete :ITSAppUsesNonExemptEncryption"
pb "Add :ITSAppUsesNonExemptEncryption bool false"
# Icono 1024 sin transparencia
ICONSET=$(find ios/App/App/Assets.xcassets/AppIcon.appiconset -maxdepth 0)
for f in "$ICONSET"/*.png; do cp assets/icon-1024.png "$f"; done
# Pantalla de inicio
for d in ios/App/App/Assets.xcassets/Splash.imageset; do
  [ -d "$d" ] && for f in "$d"/*.png; do cp assets/splash.png "$f"; done
done
echo "Info.plist:"; plutil -p "$PLIST" | grep -E "Camera|DisplayName|Photo"
