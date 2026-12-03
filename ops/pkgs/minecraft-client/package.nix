{
  lib,
  stdenvNoCC,
  fetchurl,
}:

let
  version = "2.6.12";

  # Mojang's content-addressed bootstrap release manifest. The legacy
  # Minecraft.dmg contains an old bootstrap which immediately self-updates, so
  # package the current signed release directly instead.
  bootstrapManifest = fetchurl {
    url = "https://redstone-launcher.mojang.com/release/v2/packages/7b111987c2996dd55a3ca174a8405803093d7710/manifest.json";
    sha1 = "7b111987c2996dd55a3ca174a8405803093d7710";
  };

  manifest = builtins.fromJSON (builtins.readFile bootstrapManifest);
  files = lib.filterAttrs (_: entry: entry.type == "file") manifest.files;
  fetchedFiles = lib.mapAttrs (_path: entry: {
    source = fetchurl {
      inherit (entry.downloads.raw) sha1 url;
    };
    executable = entry.executable or false;
  }) files;

  installFile = path: file: ''
    install -D -m ${if file.executable then "755" else "444"} ${file.source} \
      "$out/Applications/Minecraft.app/${path}"
  '';
in
stdenvNoCC.mkDerivation {
  pname = "minecraft-client";
  inherit version;

  dontUnpack = true;

  installPhase = lib.concatStrings (lib.mapAttrsToList installFile fetchedFiles);

  meta = {
    description = "Official Minecraft Launcher for macOS";
    homepage = "https://www.minecraft.net/download";
    license = lib.licenses.unfree;
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    platforms = lib.platforms.darwin;
  };
}
