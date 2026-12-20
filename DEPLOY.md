# Putting Always Talking With Sona on sonalinux.com

This guide is for the owner of sonalinux.com (Chase). Nothing here has
been done on the real server.

## What is needed

- One small service: `sona-social-server`. Python 3 only, no other
  libraries. It keeps everything in one SQLite file.
- A web address, for example `https://social.sonalinux.com`, with HTTPS.
  The server itself speaks plain HTTP on 127.0.0.1, so nginx (or Caddy)
  in front does HTTPS.
- Long polling: `/api/wait` requests stay open up to 25 seconds, so the
  proxy timeout must be longer than that.

## NixOS

`nixos-module.nix` in this repository adds the service. In the server's
configuration:

    imports = [ /path/to/sona-social/nixos-module.nix ];
    services.sona-social = {
      enable = true;
      package = pkgs.callPackage /path/to/sona-social/default.nix {};
      domain = "social.sonalinux.com";   # also sets up nginx and HTTPS
    };

The data is in `/var/lib/sona-social`. Back up `sona-social.db` (and
the `-wal` file next to it) like any SQLite database.

## Without NixOS

    sona-social-server --host 127.0.0.1 --port 8470 \
        --data /var/lib/sona-social --behind-proxy --quiet

and in nginx:

    location /api/media {
        proxy_pass http://127.0.0.1:8470;
        client_max_body_size 100m;
        proxy_request_buffering off;
        proxy_read_timeout 600s;
    }
    location / {
        proxy_pass http://127.0.0.1:8470;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_read_timeout 60s;
        client_max_body_size 100k;
    }

## Songs and reels

Uploaded files are kept in `media/` next to the database. Back it up
too. Songs can be up to 30 MB and reels up to 100 MB, so with nginx set
`client_max_body_size 100m;` for `/api/media` (the NixOS module does).
The files are served at `/media/NAME` with long random names and no
sign-in, because audio and video players cannot send one.

Profile pictures (PNG, JPEG, WebP, GIF, up to 5 MB) are kept and served
the same way.

## The first account

The first account made on a new server is its administrator. Make that
account yourself before you tell anyone the address. The administrator
sees reports on the web page under Reports, and can remove posts,
comments, messages and accounts.

## Sign in with Google, Facebook or Apple

These buttons stay hidden until the server has keys. Put them in
`oauth.json` in the data folder (`/var/lib/sona-social/oauth.json`),
readable only by the server. Leave out any company you do not use.

    {
      "public_url": "https://social.sonalinux.com",
      "google": {"client_id": "...", "client_secret": "..."},
      "facebook": {"client_id": "APP ID", "client_secret": "APP SECRET"},
      "apple": {"client_id": "SERVICES ID", "team_id": "...",
                "key_id": "...", "private_key_file": "/var/lib/sona-social/apple.p8"}
    }

The address to give each company (the redirect or callback address) is
`https://social.sonalinux.com/auth/google/callback`, and the same with
`facebook` or `apple` in place of `google`.

- Google: free. Google Cloud Console, APIs and Services, Credentials,
  OAuth client ID, type Web application.
- Facebook: free. developers.facebook.com, create an app with Facebook
  Login. Facebook asks for a privacy policy address and reviews the app
  before anyone else can use it.
- Apple: needs a paid Apple Developer account (99 dollars a year).
  Make a Services ID with Sign in with Apple, and a key; the key file
  (.p8) goes where `private_key_file` says.

Restart the server after changing `oauth.json`. Only the person's name
and the company's account number are kept, never their email or
password.

## Pointing the apps at it

In the desktop apps, the sign-in window has a Server address box: type
`https://social.sonalinux.com`. Once the server is live, the default in
`desktop/sona_social_client.py` (`LOCAL`) can be changed to it, so
nobody has to type it.

## Before going live

- A privacy policy and rules for what may be posted.
- Someone who reads the reports.
- Passwords are stored with scrypt; sign-in tries are limited to 10 a
  minute for each address. There is no password reset by email yet; the
  administrator would have to help.
