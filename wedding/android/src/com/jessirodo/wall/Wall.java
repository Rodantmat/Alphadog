package com.jessirodo.wall;

import android.content.Context;
import android.graphics.Color;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

// The TV wall page, full screen. If it can't load (no internet yet), it keeps trying.
class Wall {
    static final String URL = "https://jessi-rodo.rodolfoaamattos.workers.dev/tv/jessiyrodo";

    static WebView make(Context c) {
        final WebView w = new WebView(c);
        w.setBackgroundColor(Color.rgb(11, 36, 27));
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        w.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) w.postDelayed(new Runnable() { public void run() { w.loadUrl(URL); } }, 10000);
            }
        });
        w.loadUrl(URL);
        return w;
    }
}
