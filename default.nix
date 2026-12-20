# Always Talking With Sona: the server, the web page, and the Always Talking With Sona and Sona
# Messages desktop apps.
# Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0.
{ pkgs ? import <nixpkgs> {} }:
let py = pkgs.python3.withPackages (p: [ p.pygobject3 p.cryptography ]);
in pkgs.stdenv.mkDerivation {
  pname = "sona-social";
  version = "1.3.0";
  src = pkgs.lib.cleanSource ./.;
  nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
  # GStreamer plays songs and the sound of reels in the desktop app.
  buildInputs = [ pkgs.gtk3 py ] ++ (with pkgs.gst_all_1; [
    gstreamer gst-plugins-base gst-plugins-good gst-libav ]);
  dontBuild = true;
  doCheck = true;
  checkPhase = ''
    ${py}/bin/python3 tests/test_server.py
    ${py}/bin/python3 tests/test_oauth.py
  '';
  installPhase = ''
    lib=$out/lib/sona-social
    install -Dm644 desktop/sona_social_client.py $lib/sona_social_client.py
    install -Dm755 server/sona_social_server.py $lib/sona_social_server.py
    install -Dm644 server/sona_games.py $lib/sona_games.py
    install -Dm644 server/sona_oauth.py $lib/sona_oauth.py
    install -Dm644 desktop/sona_social_games.py $lib/sona_social_games.py
    install -Dm755 desktop/sona_social.py $lib/sona_social.py
    install -Dm755 desktop/sona_messages.py $lib/sona_messages.py
    mkdir -p $out/bin $out/share/sona-social
    cp -r web $out/share/sona-social/web
    for f in sona_social_server sona_social sona_messages; do
      substituteInPlace $lib/$f.py --replace-fail "#!/usr/bin/env python3" "#!${py}/bin/python3"
    done
    ln -s $lib/sona_social_server.py $out/bin/sona-social-server
    ln -s $lib/sona_social.py $out/bin/sona-social
    ln -s $lib/sona_messages.py $out/bin/sona-messages
    install -Dm644 data/sona-social.desktop $out/share/applications/sona-social.desktop
    install -Dm644 data/sona-messages.desktop $out/share/applications/sona-messages.desktop
  '';
  dontWrapGApps = true;
  postFixup = ''
    # The desktop apps need GTK's typelibs; wrap the commands in bin/.
    for f in sona-social sona-messages; do
      rm $out/bin/$f
      makeWrapper $out/lib/sona-social/''${f//-/_}.py $out/bin/$f \
        "''${gappsWrapperArgs[@]}" \
        --suffix PATH : ${pkgs.lib.makeBinPath [ pkgs.speechd pkgs.pipewire pkgs.util-linux pkgs.xdg-utils ]}
    done
  '';
  meta = {
    description = "Always Talking With Sona and Sona Messages, made for screen readers";
    license = pkgs.lib.licenses.agpl3Plus;
    mainProgram = "sona-social";
  };
}
