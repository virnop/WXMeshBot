"""
MeshBot - 配置持久化管理
配置文件存储在 %APPDATA%/meshbot/config.json (Windows)
"""

import os
import json
import sys
from pathlib import Path


def _get_config_dir() -> Path:
    """获取配置目录路径"""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home()
    config_dir = base / "meshbot"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


CONFIG_DIR = _get_config_dir()
CONFIG_FILE = CONFIG_DIR / "config.json"

# 默认配置
DEFAULT_CONFIG = {
    "wechat": None,          # {token, account_id, base_url, user_id}
    "mesh": {                # TCP 连接参数
        "host": "meshtastic.local",
        "port": 4403,
    },
    "app": {
        "start_minimized": False,
        "auto_start": False,
    },
}


class ConfigManager:
    """配置管理器（单例）"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data = None
        return cls._instance

    def load(self):
        """从文件加载配置"""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception:
                self._data = None
        if self._data is None:
            self._data = json.loads(json.dumps(DEFAULT_CONFIG))
        else:
            # 合并缺失的默认键
            for key, value in DEFAULT_CONFIG.items():
                if key not in self._data:
                    self._data[key] = json.loads(json.dumps(value))
                elif isinstance(value, dict) and isinstance(self._data[key], dict):
                    for k2, v2 in value.items():
                        if k2 not in self._data[key]:
                            self._data[key][k2] = v2
        return self

    def save(self):
        """保存配置到文件"""
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[ConfigManager] 保存配置失败: {e}")

    def get(self, section: str, key: str = None):
        """获取配置值
        get("wechat")         -> 整个 wechat section
        get("mesh", "host")   -> mesh.host
        """
        if self._data is None:
            self.load()
        if key is None:
            return self._data.get(section)
        section_data = self._data.get(section, {})
        if isinstance(section_data, dict):
            return section_data.get(key)
        return None

    def set(self, section: str, key: str = None, value=None):
        """设置配置值
        set("wechat", value={...})           -> 设置整个 section
        set("mesh", "host", "192.168.1.1")   -> 设置 mesh.host
        """
        if self._data is None:
            self.load()
        if key is None:
            self._data[section] = value
        else:
            if section not in self._data or not isinstance(self._data[section], dict):
                self._data[section] = {}
            self._data[section][key] = value
        self.save()

    def delete(self, section: str):
        """删除一个 section"""
        if self._data and section in self._data:
            self._data[section] = DEFAULT_CONFIG.get(section)
            self.save()

    @property
    def data(self) -> dict:
        if self._data is None:
            self.load()
        return self._data

    @property
    def config_dir(self) -> Path:
        return CONFIG_DIR
