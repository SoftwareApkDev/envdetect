"""
This file contains the main logic for environment detection.
"""


import platform
import os
import sys
import multiprocessing
import subprocess
import shutil

try:
    import psutil
except ImportError:
    psutil = None


def python_info():
    """Return detailed Python environment info."""
    return {
        "version": platform.python_version(),
        "version_info": tuple(sys.version_info),
        "implementation": platform.python_implementation(),
        "implementation_version": getattr(sys.implementation, "version", None),
        "compiler": platform.python_compiler(),
        "build": platform.python_build(),
        "executable": sys.executable,
        "prefix": sys.prefix,
        "exec_prefix": sys.exec_prefix,
        "platform": sys.platform,
        "is_virtualenv": (
            hasattr(sys, "real_prefix")
            or (hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix)
        ),
        "path": sys.path,
        "byteorder": sys.byteorder,
        "hash_info": sys.hash_info,
        "flags": sys.flags,
        "maxsize": sys.maxsize,
        "packages_count": len(sys.modules) if sys.modules else 0,
    }


def os_info():
    """Return OS information."""
    info: dict = {
        "system": platform.system(),  # e.g., Linux, Windows, Darwin
        "release": platform.release(),  # e.g., 10.0.22621
        "version": platform.version(),  # OS version string
        "architecture": platform.architecture()[0],  # 64bit / 32bit
        "machine": platform.machine(),  # e.g., x86_64, arm64
        "node": platform.node(),  # hostname
        "uname": platform.uname()._asdict(),  # full uname tuple
        "platform": platform.platform(),  # combined string
        "processor": platform.processor(),  # CPU identifier string
    }

    # Additional environment-specific info
    try:
        info["cwd"] = os.getcwd()  # current working directory
    except Exception:
        info["cwd"] = None

    try:
        info["home"] = os.path.expanduser("~")  # user home directory
    except Exception:
        info["home"] = None

    try:
        info["tempdir"] = os.getenv("TMPDIR") or os.getenv("TEMP") or os.getenv("TMP")
    except Exception:
        info["tempdir"] = None

    try:
        info["login_user"] = os.getlogin() if hasattr(os, "getlogin") else None
    except Exception:
        info["login_user"] = None

    try:
        info["pid"] = os.getpid()  # current process ID
        info["ppid"] = os.getppid()  # parent process ID
    except Exception:
        pass

    return info


def cpu_info():
    """Return CPU information (requires psutil for detailed stats)."""
    info = {
        "physical_cores": None,
        "total_cores": os.cpu_count(),
        "processor": platform.processor(),
    }

    # Multiprocessing-based count of physical cores (may differ from logical)
    try:
        info["physical_cores"] = multiprocessing.cpu_count()
    except Exception:
        pass

    # psutil provides much richer CPU details
    if psutil:
        try:
            info["cpu_count_physical"] = psutil.cpu_count(logical=False)
            info["cpu_count_logical"] = psutil.cpu_count(logical=True)

            freq = psutil.cpu_freq()
            if freq:
                info.update(
                    {
                        "cpu_freq_mhz_current": freq.current,
                        "cpu_freq_mhz_max": freq.max,
                        "cpu_freq_mhz_min": freq.min,
                    }
                )

            info["cpu_times"] = psutil.cpu_times()
            info["cpu_percent_per_core"] = psutil.cpu_percent(percpu=True, interval=0.1)
            info["cpu_percent_total"] = psutil.cpu_percent(interval=0.1)
            info["brand_raw"] = platform.processor()  # raw CPU brand string

            try:
                info["load_avg"] = os.getloadavg()  # only available on Unix
            except (AttributeError, OSError):
                info["load_avg"] = None
        except Exception:
            pass

    return info


def memory_info():
    """Return memory information (requires psutil for detailed stats)."""
    if not psutil:
        return {"error": "psutil not installed"}

    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        return {
            # RAM (virtual memory)
            "total": mem.total,  # total physical memory
            "available": mem.available,  # available for new processes
            "used": mem.used,  # currently used
            "free": mem.free,  # free (without buffers/cache)
            "active": getattr(mem, "active", None),  # active memory (Linux/macOS)
            "inactive": getattr(mem, "inactive", None),  # inactive memory
            "buffers": getattr(mem, "buffers", None),  # cache/buffers
            "cached": getattr(mem, "cached", None),  # cached RAM
            "shared": getattr(mem, "shared", None),  # shared memory
            "slab": getattr(mem, "slab", None),  # kernel slab memory
            "percent": mem.percent,  # percentage used

            # Swap memory
            "swap_total": swap.total,
            "swap_used": swap.used,
            "swap_free": swap.free,
            "swap_percent": swap.percent,
            "swap_sin": getattr(swap, "sin", None),  # swap ins (Linux/macOS)
            "swap_sout": getattr(swap, "sout", None),  # swap outs
        }
    except Exception as e:
        return {"error": str(e)}


def gpu_info():
    """Return GPU info (NVIDIA only, via nvidia-smi)."""
    gpus = []

    # Check if nvidia-smi is available
    if shutil.which("nvidia-smi"):
        try:
            result = subprocess.run(
                ["nvidia-smi",
                 "--query-gpu=name,memory.total,memory.used,memory.free,driver_version,utilization.gpu,"
                 "utilization.memory",
                 "--format=csv,noheader,nounits"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            lines = result.stdout.strip().split("\n")
            for line in lines:
                name, mem_total, mem_used, mem_free, driver, util_gpu, util_mem = [x.strip() for x in line.split(",")]
                gpus.append({
                    "name": name,
                    "driver_version": driver,
                    "memory_total_MB": int(mem_total),
                    "memory_used_MB": int(mem_used),
                    "memory_free_MB": int(mem_free),
                    "utilization_gpu_percent": int(util_gpu),
                    "utilization_memory_percent": int(util_mem),
                })
        except Exception as e:
            gpus.append({"error": str(e)})

    # Fallback to GPUtil (if installed)
    try:
        import GPUtil
        gpu_list = GPUtil.getGPUs()
        for gpu in gpu_list:
            gpus.append({
                "name": gpu.name,
                "driver": gpu.driver,
                "memory_total_MB": gpu.memoryTotal,
                "memory_used_MB": gpu.memoryUsed,
                "memory_free_MB": gpu.memoryFree,
                "temperature_C": gpu.temperature,
                "uuid": gpu.uuid,
                "load_percent": gpu.load * 100,
            })
    except ImportError:
        pass  # Ignore if GPUtil not installed

    # If no GPUs found
    if not gpus:
        gpus.append({"status": "No GPU detected"})

    return gpus


def environment_variables():
    """Return a dictionary of environment variables."""
    return dict(os.environ)


def environment_summary():
    """Return a full environment summary dictionary."""
    return {
        "python": python_info(),
        "os": os_info(),
        "cpu": cpu_info(),
        "memory": memory_info(),
        "gpu": gpu_info(),
        "env_vars": environment_variables(),
    }
