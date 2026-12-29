"""Hardware detection and model recommendations for universal scaling."""
from __future__ import annotations

import logging
import platform
import subprocess
import shutil
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger(__name__)


@dataclass
class GpuInfo:
    name: str
    vram_mb: int
    driver: str = ""
    cuda_available: bool = False


@dataclass
class SystemInfo:
    cpu_name: str
    cpu_cores: int
    cpu_threads: int
    ram_mb: int
    gpus: list[GpuInfo]
    os_name: str
    os_version: str
    disk_free_mb: int = 0

    @property
    def total_vram_mb(self) -> int:
        return sum(g.vram_mb for g in self.gpus)

    @property
    def has_gpu(self) -> bool:
        return any(g.vram_mb > 0 and g.cuda_available for g in self.gpus)

    @property
    def tier(self) -> str:
        vram = self.total_vram_mb
        ram = self.ram_mb
        if vram >= 24000 or ram >= 64000:
            return "high"
        if vram >= 8000 or ram >= 32000:
            return "mid-high"
        if vram >= 4000 or ram >= 16000:
            return "mid"
        if vram >= 2000 or ram >= 8000:
            return "low"
        return "minimal"


def detect_hardware() -> SystemInfo:
    import os

    cpu_name = platform.processor() or "Unknown"
    cpu_cores = os.cpu_count() or 1
    cpu_threads = cpu_cores

    ram_mb = 0
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        mem_status = ctypes.c_ulonglong()
        kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(mem_status))
        ram_mb = mem_status.value // 1024
    except Exception:
        try:
            result = subprocess.run(
                ["wmic", "computersystem", "get", "TotalPhysicalMemory", "/value"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.splitlines():
                if line.startswith("TotalPhysicalMemory="):
                    ram_mb = int(line.split("=")[1]) // (1024 * 1024)
        except Exception:
            ram_mb = 8192

    gpus: list[GpuInfo] = []
    if shutil.which("nvidia-smi"):
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    gpus.append(GpuInfo(
                        name=parts[0],
                        vram_mb=int(float(parts[1])),
                        driver=parts[2],
                        cuda_available=True,
                    ))
        except Exception as e:
            log.warning("nvidia-smi failed: %s", e)

    if not gpus:
        gpus.append(GpuInfo(name="No dedicated GPU detected", vram_mb=0))

    disk_free_mb = 0
    try:
        stat = shutil.disk_usage(os.getcwd())
        disk_free_mb = stat.free // (1024 * 1024)
    except Exception:
        pass

    info = SystemInfo(
        cpu_name=cpu_name,
        cpu_cores=cpu_cores,
        cpu_threads=cpu_threads,
        ram_mb=ram_mb,
        gpus=gpus,
        os_name=platform.system(),
        os_version=platform.version(),
        disk_free_mb=disk_free_mb,
    )
    log.info(
        "Hardware detected: %s, %d MB RAM, %d MB VRAM, tier=%s",
        info.cpu_name, info.ram_mb, info.total_vram_mb, info.tier,
        extra={"component": "system", "event": "hardware_detect"},
    )
    return info


@dataclass
class ModelRecommendation:
    model_name: str
    quantization: str
    param_size: str
    category: str
    reason: str


def recommend_models(hw: SystemInfo) -> list[ModelRecommendation]:
    recs = []
    tier = hw.tier
    vram = hw.total_vram_mb

    if tier == "minimal":
        recs.append(ModelRecommendation(
            "tinyllama", "Q4_K_M", "1.1B", "chat",
            "Fits in limited RAM, basic conversational ability"
        ))
        recs.append(ModelRecommendation(
            "qwen2.5-coder:1.5b", "Q4_K_M", "1.5B", "coding",
            "Smallest viable coding model"
        ))
    elif tier == "low":
        recs.append(ModelRecommendation(
            "phi3:mini", "Q4_K_M", "3.8B", "chat",
            "Good quality-to-size ratio for limited hardware"
        ))
        recs.append(ModelRecommendation(
            "qwen2.5-coder:3b", "Q4_K_M", "3B", "coding",
            "Capable coding in small footprint"
        ))
    elif tier == "mid":
        recs.append(ModelRecommendation(
            "llama3.1:8b", "Q4_K_M", "8B", "chat",
            "Strong general model, fits 6GB VRAM quantized"
        ))
        recs.append(ModelRecommendation(
            "qwen2.5-coder:7b", "Q4_K_M", "7B", "coding",
            "Good coding with tool calling support"
        ))
    elif tier == "mid-high":
        recs.append(ModelRecommendation(
            "llama3.1:8b", "Q5_K_M", "8B", "chat",
            "Higher quantization for better quality"
        ))
        recs.append(ModelRecommendation(
            "deepseek-coder-v2:16b", "Q4_K_M", "16B", "coding",
            "Strong coding with large context"
        ))
    else:
        recs.append(ModelRecommendation(
            "llama3.1:70b", "Q4_K_M", "70B", "chat",
            "Top-tier general model"
        ))
        recs.append(ModelRecommendation(
            "qwen2.5-coder:32b", "Q4_K_M", "32B", "coding",
            "Best available coding model"
        ))

    return recs
