from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Optional

from asa_manager.infrastructure.downloads import download_file
from asa_manager.infrastructure.process_utils import find_powershell, run_quiet, stream_process_output

try:
    import winreg  # type: ignore
except Exception:
    winreg = None


VC_REDIST_X64_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
DXWEBSETUP_URL = "https://download.microsoft.com/download/1/7/1/1718CCC4-6315-4D8E-9543-8E28A4E18C4C/dxwebsetup.exe"
AMAZON_ROOT_CA1_URL = "https://www.amazontrust.com/repository/AmazonRootCA1.cer"
AMAZON_R2M02_URL = "https://crt.r2m02.amazontrust.com/r2m02.cer"
DIRECTX_LEGACY_DLLS = [
    "d3dx9_43.dll",
    "d3dx10_43.dll",
    "d3dx11_43.dll",
    "d3dcompiler_43.dll",
    "xinput1_3.dll",
]


def reg_open_key_64(root: Any, subkey: str) -> Any:
    if winreg is None:
        raise FileNotFoundError("winreg unavailable")
    access = winreg.KEY_READ
    try:
        access |= winreg.KEY_WOW64_64KEY  # type: ignore[attr-defined]
    except Exception:
        pass
    return winreg.OpenKey(root, subkey, 0, access)


def vc14_x64_version() -> Optional[str]:
    if winreg is None:
        return None
    try:
        key_path = r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
        with reg_open_key_64(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            installed, _ = winreg.QueryValueEx(key, "Installed")
            version, _ = winreg.QueryValueEx(key, "Version")
            if int(installed) == 1:
                return str(version)
            return None
    except Exception:
        return None


def directx_registry_present() -> bool:
    if winreg is None:
        return False
    try:
        with reg_open_key_64(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\DirectX"):
            return True
    except Exception:
        return False


def has_directx_legacy(min_hits: int = 1) -> bool:
    if os.name != "nt":
        return False
    windir = os.environ.get("WINDIR", r"C:\Windows")
    candidates = [Path(windir) / "System32", Path(windir) / "SysWOW64"]
    hits = 0
    for folder in candidates:
        for dll in DIRECTX_LEGACY_DLLS:
            if (folder / dll).exists():
                hits += 1
    return hits >= min_hits


def install_vcredist(logger: logging.Logger) -> None:
    temp = Path(os.environ.get("TEMP", str(Path.home() / "AppData/Local/Temp")))
    exe = temp / "vc_redist.x64.exe"
    download_file(VC_REDIST_X64_URL, exe, logger)
    code, _ = stream_process_output([str(exe), "/install", "/passive", "/norestart"], logger)
    logger.info(f"VC++ installer exit code: {code}")


def install_directx_web(logger: logging.Logger) -> None:
    temp = Path(os.environ.get("TEMP", str(Path.home() / "AppData/Local/Temp")))
    exe = temp / "dxwebsetup.exe"
    download_file(DXWEBSETUP_URL, exe, logger)
    code, _ = stream_process_output([str(exe), "/Q"], logger)
    logger.info(f"DirectX web installer exit code: {code}")


def install_asa_certificates(logger: logging.Logger, elevated: bool = False) -> None:
    if os.name != "nt":
        logger.info("Certificate install skipped: only supported on Windows.")
        return

    ps_exe = find_powershell()
    if not ps_exe:
        raise RuntimeError("PowerShell not found; cannot import certificates.")

    temp = Path(os.environ.get("TEMP", str(Path.home() / "AppData/Local/Temp")))
    root_path = temp / f"AmazonRootCA1_{os.getpid()}.cer"
    r2m02_path = temp / f"r2m02_{os.getpid()}.cer"

    download_file(AMAZON_ROOT_CA1_URL, root_path, logger)
    download_file(AMAZON_R2M02_URL, r2m02_path, logger)

    if elevated:
        root_store = r"Cert:\LocalMachine\Root"
        ca_store = r"Cert:\LocalMachine\CA"
        logger.info("Certificate import: LocalMachine store.")
    else:
        root_store = r"Cert:\CurrentUser\Root"
        ca_store = r"Cert:\CurrentUser\CA"
        logger.info("Certificate import: CurrentUser store (non-admin).")

    def import_cert(cer_path: Path, store: str) -> None:
        ps = f"Import-Certificate -FilePath '{str(cer_path)}' -CertStoreLocation '{store}' | Out-Null"
        code, out = run_quiet([ps_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps])
        if code != 0:
            msg = out.splitlines()[-1].strip() if out else "unknown Import-Certificate error"
            raise RuntimeError(f"Import-Certificate failed for {cer_path.name} -> {store}: {msg}")

    logger.info("Installing certificates: AmazonRootCA1 -> Root, r2m02 -> CA")
    import_cert(root_path, root_store)
    import_cert(r2m02_path, ca_store)
    logger.info("Certificates installed/updated successfully.")

    try:
        root_path.unlink(missing_ok=True)  # type: ignore[arg-type]
        r2m02_path.unlink(missing_ok=True)  # type: ignore[arg-type]
    except Exception:
        pass


def ensure_dependencies_first_install(logger: logging.Logger) -> None:
    version = vc14_x64_version()
    if version:
        logger.info(f"VC++ v14 x64 OK (Version={version})")
    else:
        logger.info("VC++ v14 x64 missing -> installing...")
        install_vcredist(logger)

    dx_reg = directx_registry_present()
    dx_legacy = has_directx_legacy()

    if dx_reg and dx_legacy:
        logger.info("DirectX legacy OK (registry + legacy DLLs detected)")
    else:
        logger.info(
            f"DirectX check: registry_present={dx_reg} legacy_dlls_present={dx_legacy} -> installing DirectX websetup..."
        )
        install_directx_web(logger)

        if has_directx_legacy():
            logger.info("DirectX legacy OK (post-install)")
        else:
            logger.info("DirectX legacy DLLs still not detected after install (this can be normal).")
