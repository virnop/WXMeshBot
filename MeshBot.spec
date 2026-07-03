# -*- mode: python ; coding: utf-8 -*-
# MeshBot PyInstaller spec file
# Usage: pyinstaller MeshBot.spec --clean --noconfirm

import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

# ============================================================
# 收集各依赖包的运行时文件
# ============================================================
pyside6_datas, pyside6_binaries, pyside6_hiddenimports = collect_all("PySide6")
meshtastic_datas, meshtastic_binaries, meshtastic_hiddenimports = collect_all("meshtastic")
clawbot_datas, clawbot_binaries, clawbot_hiddenimports = collect_all("wechat_clawbot")
qrcode_datas, qrcode_binaries, qrcode_hiddenimports = collect_all("qrcode")

# ============================================================
# 合并所有数据 / 二进制 / 隐藏导入
# ============================================================
all_datas = pyside6_datas + meshtastic_datas + clawbot_datas + qrcode_datas
all_binaries = pyside6_binaries + meshtastic_binaries + clawbot_binaries + qrcode_binaries
all_hiddenimports = (
    pyside6_hiddenimports
    + meshtastic_hiddenimports
    + clawbot_hiddenimports
    + qrcode_hiddenimports
    + [
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        "PIL.ImageFont",
        "httpx",
        "httpx._transports",
        "httpx._transports.default",
        "google.protobuf",
        "google.protobuf.descriptor",
        "google.protobuf.reflection",
        "google.protobuf.symbol_database",
        "pubsub",
        "pubsub.core",
        "pubsub.core.topicobj",
        "bleak",
        "serial",
        "serial.tools",
        "serial.tools.list_ports",
    ]
)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=all_binaries,
    datas=all_datas,
    hiddenimports=all_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib",
        "numpy",
        "scipy",
        "pandas",
        "torch",
        "torchvision",
        "torchaudio",
        "tensorflow",
        "IPython",
        "jupyter",
        "notebook",
        "tkinter",
        "unittest",
        "pytest",
        "pydoc",
        "doctest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MeshBot",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="MeshBot",
)
