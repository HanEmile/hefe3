{ pkgs, ... }:

# Buildable directly (the official launcher is unfree):
#   NIXPKGS_ALLOW_UNFREE=1 nix-build -A ops.pkgs.minecraft-client
pkgs.callPackage ./package.nix { }
