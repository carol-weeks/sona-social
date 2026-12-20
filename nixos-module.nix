# NixOS service for the Always Talking With Sona server.
# Always Talking With Sona. Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0.
{ config, lib, pkgs, ... }:
let cfg = config.services.sona-social;
in {
  options.services.sona-social = {
    enable = lib.mkEnableOption "the Always Talking With Sona server";
    package = lib.mkOption {
      type = lib.types.package;
      description = "The Always Talking With Sona package (default.nix in its repository).";
    };
    port = lib.mkOption { type = lib.types.port; default = 8470; };
    domain = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      example = "social.sonalinux.com";
      description = "If set, nginx serves Always Talking With Sona here with HTTPS (Let's Encrypt).";
    };
  };

  config = lib.mkIf cfg.enable {
    systemd.services.sona-social = {
      description = "Always Talking With Sona server";
      wantedBy = [ "multi-user.target" ];
      after = [ "network.target" ];
      serviceConfig = {
        ExecStart = "${cfg.package}/bin/sona-social-server --host 127.0.0.1 "
          + "--port ${toString cfg.port} --data /var/lib/sona-social --behind-proxy --quiet";
        DynamicUser = true;
        StateDirectory = "sona-social";
        Restart = "on-failure";
        NoNewPrivileges = true;
        ProtectSystem = "strict";
        ProtectHome = true;
        PrivateTmp = true;
        PrivateDevices = true;
        RestrictAddressFamilies = [ "AF_INET" "AF_INET6" "AF_UNIX" ];
      };
    };

    services.nginx = lib.mkIf (cfg.domain != null) {
      enable = true;
      recommendedProxySettings = true;
      recommendedTlsSettings = true;
      virtualHosts.${cfg.domain} = {
        enableACME = true;
        forceSSL = true;
        locations."/" = {
          proxyPass = "http://127.0.0.1:${toString cfg.port}";
          extraConfig = ''
            proxy_read_timeout 60s;
            client_max_body_size 100k;
          '';
        };
        locations."/api/media" = {
          proxyPass = "http://127.0.0.1:${toString cfg.port}";
          extraConfig = ''
            client_max_body_size 100m;
            proxy_request_buffering off;
            proxy_read_timeout 600s;
          '';
        };
      };
    };
  };
}
