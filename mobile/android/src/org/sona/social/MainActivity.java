// Always Talking With Sona for Android: the Sona Social web page in an app. The first time, it asks for the
// server's address (a normal text box TalkBack reads); after that it opens the web page from that server,
// where everything works as in a browser: the news feed, messages, music, uploads and the sounds.
// Copyright (C) 2026 Carol Weeks and Joshua Hildebrand. GNU AGPL v3 or later.
package org.sona.social;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.util.TypedValue;
import android.view.KeyEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity {
    static final String DEFAULT_SERVER = "https://social.sonalinux.com";
    private static final int PICK_FILE = 1;
    private SharedPreferences prefs;
    private WebView web;
    private ValueCallback<Uri[]> pending;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("sona-social", MODE_PRIVATE);
        String server = prefs.getString("server", "");
        if (server.isEmpty()) showSetup(""); else showWeb(server);
    }

    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    private TextView text(LinearLayout box, String s, int sp, boolean heading) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setPadding(0, dp(8), 0, dp(8));
        if (heading) {
            t.setTypeface(Typeface.DEFAULT_BOLD);
            if (Build.VERSION.SDK_INT >= 28) t.setAccessibilityHeading(true);
        }
        box.addView(t);
        return t;
    }

    private Button button(LinearLayout box, String s, View.OnClickListener on) {
        Button bt = new Button(this);
        bt.setText(s);
        bt.setAllCaps(false);
        bt.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        bt.setOnClickListener(on);
        box.addView(bt, new LinearLayout.LayoutParams(-1, -2));
        return bt;
    }

    /** The server address screen. message: why it shows (a problem), or "". */
    private void showSetup(String message) {
        if (web != null) { web.destroy(); web = null; }
        ScrollView sv = new ScrollView(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(16), dp(16), dp(16), dp(16));
        sv.addView(box);
        text(box, "Always Talking With Sona", 26, true);
        if (!message.isEmpty()) text(box, message, 18, false);
        text(box, "The social network and messages for Sona, made for screen readers first. Type the address of "
                + "a Sona Social server, then choose Connect. Sona's own server is planned at " + DEFAULT_SERVER
                + ", but it is not running yet. Until it is, use the address of a server you or a friend runs, "
                + "like http://192.168.1.20:8470.", 17, false);
        TextView label = text(box, "Server address", 18, false);
        EditText addr = new EditText(this);
        addr.setSingleLine(true);
        addr.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        addr.setImeOptions(EditorInfo.IME_ACTION_GO);
        addr.setText(prefs.getString("server", ""));
        addr.setHint("http://192.168.1.20:8470");
        addr.setId(View.generateViewId());
        label.setLabelFor(addr.getId());
        box.addView(addr);
        Runnable go = () -> {
            String s = addr.getText().toString().trim().replaceAll("/+$", "");
            if (!s.matches("(?i)^https?://[^\\s/]+.*")) s = "https://" + s;
            prefs.edit().putString("server", s).apply();
            showWeb(s);
        };
        addr.setOnEditorActionListener((v, a, e) -> { if (a == EditorInfo.IME_ACTION_GO) { go.run(); return true; } return false; });
        button(box, "Connect", v -> go.run());
        setContentView(sv);
        setTitle("Always Talking With Sona");
    }

    private void showWeb(String server) {
        final Uri home = Uri.parse(server + "/");
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (u.getHost() != null && u.getHost().equals(home.getHost())) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (ActivityNotFoundException e) { /* nothing opens it */ }
                return true;
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    showSetup("The server at " + server + " did not answer (" + e.getDescription() + "). Check the address and "
                            + "the internet connection, then choose Connect again.");
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (pending != null) pending.onReceiveValue(null);
                pending = cb;
                try { startActivityForResult(p.createIntent(), PICK_FILE); }
                catch (ActivityNotFoundException e) { pending = null; return false; }
                return true;
            }
        });
        setContentView(web);
        web.loadUrl(home.toString());
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        if (req == PICK_FILE && pending != null) {
            pending.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data));
            pending = null;
        }
        super.onActivityResult(req, res, data);
    }

    // Back goes back in the web page; at the start it offers the server address screen, then leaves.
    @Override public boolean onKeyDown(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_BACK && web != null) {
            if (web.canGoBack()) { web.goBack(); return true; }
            new android.app.AlertDialog.Builder(this).setTitle("Always Talking With Sona")
                    .setItems(new String[] {"Change the server address", "Leave the app", "Stay here"}, (d, w) -> {
                        if (w == 0) showSetup("");
                        else if (w == 1) finish();
                    }).show();
            return true;
        }
        return super.onKeyDown(code, e);
    }

    @Override protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
