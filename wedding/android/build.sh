#!/bin/sh
# Builds the Android TV app into ../models/wall.apk with the plain SDK tools (no Gradle).
set -e
cd "$(dirname "$0")"
BT=$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)
AJ=$(ls -d "$ANDROID_HOME"/platforms/android-3* | sort -V | tail -1)/android.jar
rm -rf out && mkdir -p out/classes out/dex ../models
"$BT/aapt2" compile --dir res -o out/res.zip
"$BT/aapt2" link -o out/base.apk -I "$AJ" --manifest AndroidManifest.xml out/res.zip --min-sdk-version 23 --target-sdk-version 34
javac --release 8 -classpath "$AJ" -d out/classes src/com/jessirodo/wall/*.java
"$BT/d8" --min-api 23 --lib "$AJ" --output out/dex $(find out/classes -name '*.class')
(cd out/dex && zip -q ../base.apk classes.dex)
"$BT/zipalign" -f 4 out/base.apk out/aligned.apk
[ -f "$HOME/wall-key.jks" ] || keytool -genkeypair -keystore "$HOME/wall-key.jks" -storepass wallwall -keypass wallwall -alias wall -keyalg RSA -keysize 2048 -validity 10000 -dname CN=wall
"$BT/apksigner" sign --ks "$HOME/wall-key.jks" --ks-pass pass:wallwall --out ../models/wall.apk out/aligned.apk
"$BT/apksigner" verify ../models/wall.apk && ls -l ../models/wall.apk
