package com.jessirodo.wall;

import android.service.dreams.DreamService;

// The same wall as the TV's screensaver, so it can start by itself.
public class Saver extends DreamService {
    @Override
    public void onAttachedToWindow() {
        super.onAttachedToWindow();
        setInteractive(false);
        setFullscreen(true);
        setScreenBright(true);
        setContentView(Wall.make(this));
    }
}
