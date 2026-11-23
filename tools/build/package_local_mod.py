#!/usr/bin/env python3
"""把已提交的 mod/ 打成本地候选 ZIP，可选择采用工作区的游戏美术文件。"""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/validation"))
from check_mod import OWNED, SCRIPT_EXTENSIONS, parse, scalar, walk


MOD_ID = "aemusa_artifact_user"
MOD_PATH = f"mod/{MOD_ID}"
INSTALL_GUIDE = "docs/project/local_candidate_installation.md"
ART_EXTENSIONS = (".anim", ".dds", ".mesh", ".png", ".tga")
ASSET_REPORT = "构建资产检查.json"


def check_asset_dependencies(archive, available, game_dir=None):
    """核对提交文本的直接资源依赖；复用静态检查器解析，不猜隐式GFX注册或网格内部引用。"""
    available = {name.casefold() for name in available}
    references = {}
    # 这些通用目录不是Mod专属命名空间，不能据此将原版资源判成缺少本地美术。
    shared_dirs = {"gfx", "gfx/models", "gfx/models/ships", "gfx/interface", "interface"}

    def reference(source, entry, value, local=False):
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or ":" in value or "\\" in value:
            raise ValueError(f"资源路径越界或无效：{source}:{entry.line} → {value}")
        record = references.setdefault(path.as_posix(), {"local": False, "sources": []})
        record["local"] |= local or bool(OWNED.search(value))
        record["sources"].append({"file": source, "line": entry.line})

    for info in archive.infolist():
        if info.is_dir() or not info.filename.startswith(MOD_PATH + "/"):
            continue
        source = info.filename[len(MOD_PATH) + 1:]
        if PurePosixPath(source).suffix.lower() not in SCRIPT_EXTENSIONS:
            continue
        entries = parse(archive.read(info).decode("utf-8-sig"))
        parent = PurePosixPath(source).parent
        for entry, parents in walk(entries):
            if isinstance(entry.value, list):
                if entry.key != "pdxmesh":
                    continue
                mesh = scalar(entry.value, "file")
                mesh_path = PurePosixPath(mesh) if mesh and mesh.startswith("gfx/") else parent / (mesh or "")
                mesh_dir = mesh_path.parent if mesh else parent
                mesh_local = (f"{MOD_PATH}/{mesh_path}".casefold() in available
                              or bool(OWNED.search(mesh_path.as_posix()))
                              or (parent.as_posix() not in shared_dirs and mesh_path.is_relative_to(parent)))
                # 短名纹理相对被注册网格目录。afe32等短名前缀无需列入OWNED正则。
                for texture, _ in walk(entry.value):
                    if (texture.key in {"texture_diffuse", "texture_normal", "texture_specular"}
                            and isinstance(texture.value, str) and not texture.value.startswith("gfx/")
                            and PurePosixPath(texture.value).suffix.lower() in ART_EXTENSIONS):
                        reference(source, texture, (mesh_dir / texture.value).as_posix(),
                                  mesh_local)
                continue
            value = entry.value
            if PurePosixPath(value).suffix.lower() not in ART_EXTENSIONS:
                continue
            if value.startswith("gfx/"):
                local = parent.as_posix() not in shared_dirs and PurePosixPath(value).is_relative_to(parent)
                reference(source, entry, value, local)
            elif (entry.key in {"file", "texturefile", "textureFile"}
                  and parent.as_posix().startswith("gfx/")):
                # .asset中的短名动画；原版同目录资源仍允许由--game-dir确认。
                reference(source, entry, (parent / value).as_posix(), parent.as_posix() not in shared_dirs)

    missing_local, missing_game, unverified_game, verified_game = [], [], [], []
    for path, record in sorted(references.items()):
        if f"{MOD_PATH}/{path}".casefold() in available:
            continue
        if game_dir and (game_dir / path).is_file():
            verified_game.append(path)
            continue
        detail = {"path": path, "references": record["sources"]}
        if record["local"]:
            missing_local.append(detail)
        elif game_dir:
            missing_game.append(detail)
        else:
            unverified_game.append(detail)
    missing = bool(missing_local or missing_game)
    return {"schema_version": 1, "checked_direct_paths": len(references),
            "local_assets_complete": not missing_local,
            "can_install_complete_mod": False if missing else None if unverified_game else True,
            "status": "incomplete_source_snapshot" if missing else
                      "game_assets_unverified" if unverified_game else "direct_dependencies_complete",
            "missing_local_assets": missing_local, "missing_game_assets": missing_game,
            "unverified_game_assets": unverified_game, "verified_game_assets": verified_game,
            "limitations": ["只核对文本中的直接文件路径，不证明隐式实体/材质关系或游戏运行通过。"]}


def git(*args):
    # 从同一份 Git 快照读取所有平台上的原始文件，不受工作区自动换行影响。
    return subprocess.check_output(["git", "-c", "core.autocrlf=false", *args], cwd=ROOT)


def checked_art_path(path):
    # 同时挡住文件链接、目录联接点和通过祖先目录跳出的文件。
    entry = path.lstat()
    if (path.resolve(strict=True) != path or stat.S_ISLNK(entry.st_mode)
            or (stat.S_ISREG(entry.st_mode) and entry.st_nlink > 1)
            or getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"本地美术路径含链接或重解析点：{path}")
    return entry


def local_art_files():
    gfx = ROOT / "mod/gfx"
    if not stat.S_ISDIR(checked_art_path(gfx).st_mode):
        raise ValueError(f"本地美术根目录无效：{gfx}")
    directories = [gfx]
    files = {}
    while directories:
        for path in sorted(directories.pop().iterdir()):
            entry = checked_art_path(path)
            if stat.S_ISDIR(entry.st_mode):
                directories.append(path)
            elif path.suffix.lower() in ART_EXTENSIONS:
                if not stat.S_ISREG(entry.st_mode):
                    raise ValueError(f"本地美术须为普通文件：{path}")
                relative = path.relative_to(gfx).as_posix()
                if "\\" in relative or ":" in relative:
                    raise ValueError(f"本地美术路径不能用于 Windows 安装包：{path}")
                files[f"{MOD_PATH}/gfx/{relative}"] = path
    return files


def add_local_art(archive, files, date_time):
    for name, path in sorted(files.items()):
        entry = checked_art_path(path)
        info = zipfile.ZipInfo(name, date_time=date_time)
        info.compress_type = zipfile.ZIP_DEFLATED
        with path.open("rb") as source:
            if not os.path.samestat(entry, os.fstat(source.fileno())):
                raise ValueError(f"读取前本地美术已更换，请重新打包：{path}")
            with archive.open(info, "w") as destination:
                shutil.copyfileobj(source, destination)
            final = checked_art_path(path)
            if (not os.path.samestat(entry, final)
                    or (entry.st_size, entry.st_mtime_ns) != (final.st_size, final.st_mtime_ns)):
                raise ValueError(f"打包中本地美术已变动，请重新打包：{path}")


def build(output_dir, local_art=False, game_dir=None):
    revision = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    tree = f"{revision}:mod"
    files = git("ls-tree", "-rz", "--name-only", tree).decode("utf-8").split("\0")
    expected = {f"{MOD_PATH}/{name}" for name in files if name}
    output_dir = output_dir.resolve()
    if game_dir is not None:
        game_dir = Path(game_dir).resolve(strict=True)
        if not game_dir.is_dir():
            raise ValueError("--game-dir 必须是游戏安装目录")
    archive_paths = []
    art = {}
    suffix = ""
    if local_art:
        if not output_dir.is_relative_to(ROOT) or output_dir.is_relative_to(ROOT / "mod"):
            raise ValueError("本地美术候选包须输出到仓库的 Git 忽略目录，例如 temp/local_mod_candidates")
        relative_output = output_dir.relative_to(ROOT)
        ignored = subprocess.run(["git", "check-ignore", "-q", "--", relative_output.as_posix() + "/"],
                                 cwd=ROOT)
        if ignored.returncode != 0:
            raise ValueError("本地美术候选包须输出到仓库的 Git 忽略目录")
        art = local_art_files()
        # 工作区提供二进制资源。提交中的美术缺失时中止，防止误发残缺包。
        tracked_art = {name for name in expected if name.startswith(f"{MOD_PATH}/gfx/")
                       and Path(name).suffix.lower() in ART_EXTENSIONS}
        missing = sorted(tracked_art - art.keys())
        if missing or not art:
            raise ValueError("缺少本地美术：" + (missing[0] if missing else "mod/gfx 下没有游戏美术文件"))
        expected -= tracked_art
        archive_paths = ["--", ".", *(f":(exclude,glob,icase)gfx/**/*{ext}" for ext in ART_EXTENSIONS)]
        suffix = "-local-art"
    all_files = expected | art.keys()
    if len({name.casefold() for name in all_files}) != len(all_files):
        raise ValueError("运行文件包含 Windows 无法区分的同名路径")

    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{MOD_ID}-candidate-{revision[:12]}{suffix}.zip"
    # 临时文件与成品同盘。检查通过才替换同一版本的成品，中断时可直接重试。
    with tempfile.TemporaryDirectory(prefix=".aemusa-", dir=output_dir) as temporary:
        candidate = Path(temporary) / "candidate.zip"
        commit_time = git("show", "-s", "--format=%cI", revision).decode("ascii").strip()
        git("archive", "--format=zip", f"--mtime={commit_time}", f"--prefix={MOD_PATH}/",
            f"--output={candidate}", tree, *archive_paths)
        with zipfile.ZipFile(candidate, "a") as archive:
            entries = [item for item in archive.infolist() if not item.is_dir()]
            if {item.filename for item in entries} != expected or len(entries) != len(expected):
                raise ValueError("ZIP 中的运行文件与 Git 中的 mod/ 清单不一致")
            if any(stat.S_ISLNK(item.external_attr >> 16) for item in entries):
                raise ValueError("运行目录含符号链接，普通 Windows 解压无法安装其目标")
            inner = archive.getinfo(f"{MOD_PATH}/descriptor.mod")
            descriptor = archive.read(inner).decode("utf-8-sig")
            fields = {entry.key: entry.value for entry in parse(descriptor)}
            if not all(isinstance(fields.get(key), str) and fields[key].strip()
                       for key in ("name", "version", "supported_version")):
                raise ValueError("descriptor.mod 缺少模组名称、版本或适配版本")
            if {"path", "archive", "remote_file_id"} & fields.keys():
                raise ValueError("包内 descriptor.mod 带有本地路径、压缩包路径或工坊绑定")

            # 必需资产来自提交中的定义，不能只看哪些二进制曾被Git跟踪。
            closure = check_asset_dependencies(archive, all_files, game_dir)
            closure.update({"revision": revision, "mode": "local_art" if local_art else "git_snapshot"})
            missing = closure["missing_local_assets"] + closure["missing_game_assets"]
            if local_art and missing:
                first = missing[0]
                where = first["references"][0]
                raise ValueError(f"直接资源依赖缺失：{first['path']}（{where['file']}:{where['line']}），"
                                 f"共 {len(missing)} 项；候选包未替换")

            # 启动器从游戏用户资料目录解析外层 path，包内描述符保留提交中的原文。
            registration = descriptor.rstrip() + f'\npath="{MOD_PATH}"\n'
            guide = git("show", f"{revision}:{INSTALL_GUIDE}").decode("utf-8-sig").rstrip()
            if local_art:
                add_local_art(archive, art, inner.date_time)
                guide += (f"\n\n本机美术候选包。脚本、资源定义和本说明取自 Git 提交 `{revision}`。"
                          f"本包的 {len(art)} 个模型、动画与贴图文件取自构建时本机的 mod/gfx。\n")
            else:
                guide += f"\n\n本包的游戏文件取自 Git 提交 `{revision}`。\n"
            if missing:
                destination = output_dir / f"{MOD_ID}-candidate-{revision[:12]}-source-snapshot.zip"
                guide = ("# 源码快照：资源不完整，不可直接作为完整Mod安装\n\n"
                         "本包保留Git快照，缺少定义直接引用的资源。请在本机补齐资源后使用"
                         " `--local-art` 重新打包；缺项见 `构建资产检查.json`。\n\n" + guide)
            elif closure["unverified_game_assets"]:
                guide = ("本包的本地直接资源已齐；原版资源路径尚未核验。可通过 `--game-dir` "
                         "指定实际游戏目录后打包，详细状态见 `构建资产检查.json`。\n\n" + guide)
            else:
                guide += "\n直接资源依赖核对通过；这不代表实机或发布验收通过。\n"
            for name, content in ((f"{MOD_PATH}.mod", registration), ("安装与存档说明.md", guide),
                                  (ASSET_REPORT, json.dumps(closure, ensure_ascii=False, indent=2) + "\n")):
                info = zipfile.ZipInfo(name, date_time=inner.date_time)
                archive.writestr(info, content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

        with zipfile.ZipFile(candidate) as archive:
            broken = archive.testzip()
            if broken is not None:
                raise ValueError(f"ZIP 完整性检查失败：{broken}")
        candidate.replace(destination)

    return destination, len(all_files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "temp/local_mod_candidates",
                        help="候选包输出目录，默认为项目 temp/local_mod_candidates")
    parser.add_argument("--local-art", action="store_true",
                        help="在已提交的脚本与资源定义上使用 mod/gfx 下本机的模型、动画和贴图")
    parser.add_argument("--game-dir", type=Path,
                        help="可选：核验明确引用的原版资源，避免把原版文件计为Mod缺失")
    args = parser.parse_args()
    try:
        archive_path, file_count = build(args.output_dir, args.local_art, args.game_dir)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"打包失败：{error}\n")
    with zipfile.ZipFile(archive_path) as archive:
        closure = json.loads(archive.read(ASSET_REPORT))
    print(f"{archive_path}\n共 {file_count} 个游戏文件，另附启动器注册文件、安装说明及资产检查。")
    print(json.dumps({"asset_status": closure["status"],
                      "can_install_complete_mod": closure["can_install_complete_mod"],
                      "missing_local_assets": len(closure["missing_local_assets"]),
                      "unverified_game_assets": len(closure["unverified_game_assets"])}, ensure_ascii=False))
