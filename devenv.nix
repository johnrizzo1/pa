{ pkgs, lib, config, inputs, ... }:

{
  packages = [
    pkgs.git
    pkgs.nodejs_22
    pkgs.nodePackages.npm
    # Tauri dependencies
    pkgs.webkitgtk_4_1
    pkgs.gtk3
    pkgs.cairo
    pkgs.gdk-pixbuf
    pkgs.glib
    pkgs.dbus
    pkgs.openssl_3
    pkgs.librsvg
    pkgs.libsoup_3
  ];
  languages.rust.enable = true;
  languages.python.enable = true;
  languages.python.venv.enable = true;
  languages.python.uv.enable = true;

  enterShell = ''
    git --version
  '';

  enterTest = ''
    echo "Running tests"
    git --version | grep --color=auto "${pkgs.git.version}"
  '';

  dotenv.enable = true;
  difftastic.enable = true;
  # See full reference at https://devenv.sh/reference/options/
}
