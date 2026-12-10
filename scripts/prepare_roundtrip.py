import argparse
import json
import os
import re
import shutil
import uuid
from pathlib import Path


RITSU_LIB_COMPAT_TARGET = "0.111.0"
RITSU_LIB_RPAK_SINCE = (0, 6, 17)


def main():
    parser = argparse.ArgumentParser(description="准备独立的游戏验证目录。")
    parser.add_argument("--game-dir", required=True, type=Path)
    parser.add_argument("--ritsu-lib-dir", type=Path, default=os.environ.get("RitsuLibDir"))
    parser.add_argument("--language", choices=("eng", "zhs"), default="eng")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    game = args.game_dir.expanduser().resolve()
    runtime = root / ".tmp" / "roundtrip" / "runtime"
    build = root / "src" / "Sts2Agent" / "bin" / "Debug" / "net9.0"
    windows = os.name == "nt"
    executable = "SlayTheSpire2.exe" if windows else "SlayTheSpire2"
    if not (game / executable).is_file():
        parser.error(f"游戏目录中缺少 {executable}。")
    release = json.loads((game / "release_info.json").read_text(encoding="utf-8"))
    if release.get("version") != "v0.111.1":
        parser.error("当前构建目标为 v0.111.1，请使用该版本的完整游戏目录。")
    if not (build / "Sts2Agent.dll").is_file():
        parser.error("请先构建 src/Sts2Agent/Sts2Agent.csproj。")
    if not args.ritsu_lib_dir:
        parser.error("请配置 RitsuLibDir 或 --ritsu-lib-dir，指向完整的 RitsuLib 运行时。")
    library = args.ritsu_lib_dir.expanduser().resolve()
    compat = f"compat/{RITSU_LIB_COMPAT_TARGET}"
    required = ("mod_manifest.json", "RitsuLib.References.props", "STS2-RitsuLib.dll",
                "ritsulib-variants.manifest", f"{compat}/STS2-RitsuLib.dll",
                f"{compat}/STS2-RitsuLib.Runtime.dll", "shared/STS2-RitsuLib.Shared.dll",
                "shared/STS2-RitsuLib.Ui.dll", "shared/STS2-RitsuLib.Settings.dll")
    if any(not (library / name).is_file() for name in required):
        parser.error(f"RitsuLib 目录不完整或缺少 {compat}。")
    manifest = json.loads((library / "mod_manifest.json").read_text(encoding="utf-8"))
    version = manifest.get("version")
    version_parts = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", version) if isinstance(version, str) else None
    if manifest.get("id") != "STS2-RitsuLib" or version_parts is None:
        parser.error("RitsuLib 清单须包含有效的版本号和 STS2-RitsuLib 标识。")
    assets = "assets.rpak" if tuple(map(int, version_parts.groups())) >= RITSU_LIB_RPAK_SINCE else "assets.zip"
    if not (library / assets).is_file():
        parser.error(f"RitsuLib {version} 缺少资源文件 {assets}。")
    installation = runtime.parent / "installation.json"
    if installation.exists():
        previous = json.loads(installation.read_text())
        if previous.get("game_dir") != str(game):
            parser.error("运行目录已绑定其他游戏安装位置；请先保留验证证据并重建 .tmp/roundtrip，避免混用资源。")
    elif runtime.exists() and any(runtime.iterdir()):
        parser.error("运行目录已有文件但缺少安装记录；请先保留证据并重建 .tmp/roundtrip。")
    runtime.mkdir(parents=True, exist_ok=True)
    for source in game.iterdir():
        name = source.name.casefold() if windows else source.name
        if name in ("mods", "_disable", "override.cfg", "probe.gd"):
            continue
        target = runtime / source.name
        if windows or source.name == executable:
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
            else:
                shutil.copy2(source, target)
        elif not target.exists():
            target.symlink_to(source, target_is_directory=source.is_dir())
    destination = runtime / "mods" / "Sts2Agent"
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("Sts2Agent.dll", "Sts2Agent.json"):
        shutil.copy2(build / name, destination / name)
    installed_library = runtime / "mods" / "STS2-RitsuLib"
    # Inherit workspace permissions so the desktop game can read a copy staged over SSH.
    staging = runtime.parent / f".ritsulib-{uuid.uuid4().hex}"
    staging.mkdir()
    try:
        staged_library = staging / "STS2-RitsuLib"
        shutil.copytree(library, staged_library)
        if installed_library.is_symlink():
            installed_library.unlink()
        elif installed_library.exists():
            shutil.rmtree(installed_library)
        staged_library.rename(installed_library)
    finally:
        shutil.rmtree(staging)
    (runtime / "override.cfg").write_text(
        '[application]\nconfig/use_custom_user_dir=true\n'
        'config/custom_user_dir_name="sts2_agent-roundtrip"\n'
    )
    settings = runtime.parent / "userdata" / "sts2_agent-roundtrip" / "default" / "1" / "settings.save"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps({
        "schema_version": 8, "language": args.language, "fullscreen": False,
        "skip_intro_logo": True, "seen_ea_disclaimer": True,
        "mod_settings": {"mods_enabled": True, "mod_list": []},
    }, indent=2) + "\n")
    installation.write_text(json.dumps({
        "game_dir": str(game), "runtime": str(runtime),
        "release": release,
        "ritsulib": {"version": version, "api": RITSU_LIB_COMPAT_TARGET, "source": str(library)},
    }, indent=2) + "\n")
    print(runtime)


if __name__ == "__main__":
    main()
