#!/usr/bin/env python3
"""
AETF-Agent 启动器
AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台

用法:
  python run.py                     # 启动所有服务 (API + 前端)
  python run.py --api-only          # 仅启动 API 后端
  python run.py --frontend-only     # 仅启动 Streamlit 前端
  python run.py --frontend-react    # 启动 React 前端 (Vite)
  python run.py --no-browser        # 不自动打开浏览器
  python run.py --api-port 9000     # 自定义 API 端口
  python run.py --fe-port 9500      # 自定义前端端口
"""

import subprocess
import sys
import os
import time
import argparse
import webbrowser
import urllib.request
from pathlib import Path

# ========== 清除代理环境变量 ==========
# 防止系统代理（如 Clash）拦截 localhost 请求导致 502 错误
for _proxy_key in [
    "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
    "all_proxy", "ALL_PROXY",
]:
    os.environ.pop(_proxy_key, None)
os.environ["NO_PROXY"] = "localhost,127.0.0.1,0.0.0.0"
os.environ["no_proxy"] = "localhost,127.0.0.1,0.0.0.0"

PROJECT_ROOT = Path(__file__).resolve().parent

# ANSI 颜色
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def print_banner():
    print()
    print(f"{GREEN}{'=' * 55}{RESET}")
    print(f"{GREEN}   AETF-Agent | AI ETF 研究与策略验证平台{RESET}")
    print(f"{GREEN}{'=' * 55}{RESET}")


def check_python():
    """检查 Python 版本"""
    if sys.version_info < (3, 10):
        sys.exit(f"{RED}需要 Python 3.10+，当前 {sys.version_info.major}.{sys.version_info.minor}{RESET}")
    print(f"  {GREEN}✓{RESET} Python {sys.version_info.major}.{sys.version_info.minor}")


def check_deps():
    """检查核心依赖"""
    required = [
        ("FastAPI", "fastapi"),
        ("Streamlit", "streamlit"),
        ("Pandas", "pandas"),
        ("AKShare", "akshare"),
    ]
    missing = []
    for name, pkg in required:
        try:
            __import__(pkg)
            print(f"  {GREEN}✓{RESET} {name}")
        except ImportError:
            print(f"  {RED}✗{RESET} {name} (未安装)")
            missing.append(pkg)
    if missing:
        print(f"\n  {YELLOW}缺少依赖: {', '.join(missing)}{RESET}")
        print(f"  {YELLOW}执行: pip install {' '.join(missing)}{RESET}")
        return False
    return True


def check_env():
    """检查 .env 是否存在"""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        print(f"  {YELLOW}⚠{RESET} .env 文件不存在，将从 .env.example 复制")
        example = PROJECT_ROOT / ".env.example"
        if example.exists():
            import shutil
            shutil.copy(example, env_path)
            print(f"  {GREEN}✓{RESET} 已创建 .env，请填写 API Key 后重新启动")
        return False
    print(f"  {GREEN}✓{RESET} .env 配置文件")
    return True


def check_port(port):
    """检查端口是否被占用"""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("localhost", port)) != 0


def start_api(host="0.0.0.0", port=8000):
    """启动 FastAPI 后端"""
    if not check_port(port):
        print(f"  {YELLOW}⚠{RESET} 端口 {port} 已被占用，尝试关闭旧进程...")
        if sys.platform == "win32":
            os.system(f"for /f \"tokens=5\" %a in ('netstat -ano ^| findstr :{port} ^| findstr LISTENING') do taskkill /PID %a /F >nul 2>&1")
        time.sleep(1)

    print(f"  {GREEN}▶{RESET} API 后端 {DIM}(http://{host}:{port}){RESET}")
    # 日志输出到文件，便于排查问题
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = open(log_dir / "api.log", "a", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app",
         "--host", host, "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    proc._log_file = log_file  # 保持引用，防止被 GC
    return proc


def start_frontend(port=8501):
    """启动 Streamlit 前端"""
    print(f"  {GREEN}▶{RESET} Streamlit 前端 {DIM}(http://localhost:{port}){RESET}")
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run",
         "app/frontend/dashboard.py",
         "--server.port", str(port),
         "--server.headless", "true"],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc


def start_frontend_react(port=5173):
    """启动 React 前端 (Vite dev server)"""
    frontend_dir = PROJECT_ROOT / "frontend"
    if not frontend_dir.exists():
        print(f"  {RED}✗{RESET} frontend/ 目录不存在")
        return None
    print(f"  {GREEN}▶{RESET} React 前端 (Vite) {DIM}(http://localhost:{port}){RESET}")
    env = os.environ.copy()
    env["VITE_PORT"] = str(port)
    # On Windows, npm needs shell=True or use npm.cmd
    use_shell = sys.platform == "win32"
    proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=str(frontend_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        shell=use_shell,
    )
    return proc


def wait_for_server(port, name="服务", timeout=15):
    """等待服务就绪"""
    print(f"    等待 {name} 就绪", end="", flush=True)
    for i in range(timeout):
        try:
            urllib.request.urlopen(f"http://localhost:{port}", timeout=1)
            print(f" {GREEN}✓{RESET}")
            return True
        except Exception:
            print(".", end="", flush=True)
            time.sleep(1)
    print(f" {RED}超时{RESET}")
    return False


def trigger_data_refresh(port=8000):
    """启动后自动触发数据预加载，确保数据新鲜度。"""
    print(f"\n  {BOLD}数据刷新{RESET}")
    print(f"    正在触发数据预加载", end="", flush=True)
    try:
        # 先检查预加载状态
        req = urllib.request.Request(
            f"http://localhost:{port}/api/v1/prefetch/status",
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            import json
            status = json.loads(resp.read())
            last_date = status.get("fetch_date", "")
            from datetime import datetime
            today = datetime.now().strftime("%Y-%m-%d")
            if last_date == today:
                print(f" {GREEN}✓ 今日数据已存在，跳过{RESET}")
                return
    except Exception:
        pass

    # 触发预加载
    try:
        req = urllib.request.Request(
            f"http://localhost:{port}/api/v1/prefetch/run",
            method="POST",
            headers={"Content-Type": "application/json"},
            data=b"{}",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            import json
            result = json.loads(resp.read())
            status = result.get("status", "unknown")
            if status == "skipped":
                print(f" {GREEN}✓ 已有最新数据，跳过{RESET}")
            else:
                print(f" {GREEN}✓ 预加载已触发 ({status}){RESET}")
    except Exception as e:
        print(f" {YELLOW}⚠ 预加载触发失败（不影响启动）: {e}{RESET}")


def stop_all(procs):
    """停止所有子进程"""
    for p in procs:
        if p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    for p in procs:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
        # 关闭日志文件句柄
        log_file = getattr(p, "_log_file", None)
        if log_file and not log_file.closed:
            log_file.close()


def main():
    parser = argparse.ArgumentParser(
        description="AETF-Agent 启动器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run.py                     启动所有服务
  python run.py --api-only          仅启动 API
  python run.py --frontend-only     仅启动前端
  python run.py --no-browser        不打开浏览器
        """,
    )
    parser.add_argument("--api-only", action="store_true", help="仅启动 API 后端")
    parser.add_argument("--frontend-only", action="store_true", help="仅启动 Streamlit 前端")
    parser.add_argument("--frontend-react", action="store_true", help="启动 React 前端 (Vite)")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--api-host", default="0.0.0.0", help="API 监听地址 (默认 0.0.0.0)")
    parser.add_argument("--api-port", type=int, default=8000, help="API 端口 (默认 8000)")
    parser.add_argument("--fe-port", type=int, default=8501, help="前端端口 (默认 8501)")
    parser.add_argument("--react-port", type=int, default=5173, help="React 前端端口 (默认 5173)")
    args = parser.parse_args()

    print_banner()

    # 清除代理环境变量，防止代理拦截本地请求
    clear_proxy_env()
    print(f"  {GREEN}✓{RESET} 已清除代理环境变量（避免 localhost 被代理拦截）")

    # 环境检查
    print(f"\n  {BOLD}环境检查{RESET}")
    check_python()
    check_env()

    print(f"\n  {BOLD}依赖检查{RESET}")
    if not check_deps():
        sys.exit(1)

    # 切换工作目录
    os.chdir(PROJECT_ROOT)

    start_be = not args.frontend_only
    # React frontend replaces Streamlit; --frontend-react takes priority over --frontend-only
    if args.frontend_react:
        start_fe = False
        start_react = not args.frontend_only
    else:
        start_fe = not args.api_only
        start_react = False
    procs = []

    try:
        print(f"\n  {BOLD}启动服务{RESET}\n")
        if start_be:
            procs.append(start_api(args.api_host, args.api_port))
        if start_fe:
            time.sleep(1)
            procs.append(start_frontend(args.fe_port))
        if start_react:
            time.sleep(1)
            react_proc = start_frontend_react(args.react_port)
            if react_proc:
                procs.append(react_proc)
            else:
                print(f"  {RED}React 前端启动失败{RESET}")
                if not start_be:
                    return

        if not procs:
            print(f"  {YELLOW}没有选择任何服务{RESET}")
            return

        # 等待就绪
        print()
        if start_be:
            wait_for_server(args.api_port, "API", 15)
        if start_fe:
            wait_for_server(args.fe_port, "前端", 20)
        if start_react:
            wait_for_server(args.react_port, "React 前端", 20)

        # 自动触发数据刷新（后台异步，不阻塞启动）
        if start_be:
            trigger_data_refresh(args.api_port)

        # 输出信息
        print(f"\n  {GREEN}{BOLD}✅ 服务已启动{RESET}")
        if start_be:
            print(f"    {GREEN}●{RESET} API:     http://localhost:{args.api_port}")
            print(f"    {GREEN}●{RESET} API 文档: http://localhost:{args.api_port}/docs")
        if start_fe:
            print(f"    {GREEN}●{RESET} 前端:     http://localhost:{args.fe_port}")
        if start_react:
            print(f"    {GREEN}●{RESET} React:   http://localhost:{args.react_port}")

        # 打开浏览器
        if not args.no_browser:
            time.sleep(1)
            if start_react:
                webbrowser.open(f"http://localhost:{args.react_port}")
            elif start_fe:
                webbrowser.open(f"http://localhost:{args.fe_port}")
            elif start_be:
                webbrowser.open(f"http://localhost:{args.api_port}/docs")

        print(f"\n  {DIM}按 Ctrl+C 停止所有服务...{RESET}\n")

        # 保持运行，同时监控进程健康
        restart_count = {}
        max_restarts = 3
        while any(p.poll() is None for p in procs):
            for i, p in enumerate(procs):
                if p.poll() is not None:
                    exit_code = p.returncode
                    restart_count[i] = restart_count.get(i, 0) + 1
                    if restart_count[i] <= max_restarts:
                        print(f"\n  {YELLOW}⚠ 进程异常退出 (code={exit_code})，正在重启... (第{restart_count[i]}次){RESET}")
                        if start_be and i == 0:
                            procs[i] = start_api(args.api_host, args.api_port)
                            time.sleep(3)
                        elif start_react:
                            react_proc = start_frontend_react(args.react_port)
                            if react_proc:
                                procs[i] = react_proc
                    else:
                        print(f"\n  {RED}✗ 进程重启次数超限，请检查 logs/api.log{RESET}")
            time.sleep(2)

    except KeyboardInterrupt:
        print(f"\n\n  {YELLOW}正在停止服务...{RESET}")
    finally:
        stop_all(procs)
        print(f"  {GREEN}✅ 服务已停止{RESET}")


if __name__ == "__main__":
    main()
