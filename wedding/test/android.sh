adb shell 'echo "chrome --disable-fre --no-default-browser-check --no-first-run" > /data/local/tmp/chrome-command-line'
adb shell am set-debug-app --persistent com.android.chrome
adb reverse tcp:8790 tcp:8790
adb shell dumpsys package com.android.chrome | grep versionName | head -1
node wedding/test/phone.mjs android
