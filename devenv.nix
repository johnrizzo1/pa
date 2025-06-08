{ pkgs, lib, config, inputs, ... }:

{
  packages = with pkgs; [
    git
    nodePackages.npm
    newman
    # Tauri dependencies
    # webkitgtk_4_1
    gtk3
    cairo
    gdk-pixbuf
    glib
    dbus
    librsvg
    libsoup_3
    lsof
    postgresql
  ];
  languages.rust.enable = true;
  languages.python.enable = true;
  languages.python.venv.enable = true;
  languages.python.uv.enable = true;
  languages.javascript.enable = true;
  languages.typescript.enable = true;
  languages.c.enable = true;
  languages.cplusplus.enable = true;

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
