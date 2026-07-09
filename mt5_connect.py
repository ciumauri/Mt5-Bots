import os
import subprocess
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import MetaTrader5 as mt5


def _load_dotenv() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip().strip("\r")
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ[key] = value


_load_dotenv()

MT5_LOGIN = int(os.getenv("MT5_LOGIN", "334913960"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER = os.getenv("MT5_SERVER", "XMGlobal-MT5 9")
MT5_PATH = r"C:\Program Files\XM Global MT5\terminal64.exe"
MT5_DIR = r"C:\Program Files\XM Global MT5"
MT5_IPC_WAIT_S = int(os.getenv("MT5_IPC_WAIT_S", "120"))
MT5_BROKER_WAIT_S = int(os.getenv("MT5_BROKER_WAIT_S", "90"))

_MARGIN_MODE = {0: "Netting", 1: "Exchange", 2: "Hedge"}
_IPC_ERROR_CODES = frozenset({-10001, -10002, -10003})
_last_reconnect_log = 0.0


def _try_ipc() -> bool:
    if mt5.initialize(timeout=5000):
        return True
    mt5.shutdown()
    return False


def _launch_terminal() -> None:
    print("Abrindo MetaTrader 5...")
    subprocess.Popen(
        [MT5_PATH],
        cwd=MT5_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_ipc() -> None:
    deadline = time.time() + MT5_IPC_WAIT_S
    while time.time() < deadline:
        if _try_ipc():
            print("Terminal respondeu (IPC ok).")
            return
        print("Aguardando terminal...")
        time.sleep(5)
    raise RuntimeError(
        f"MT5 não respondeu em {MT5_IPC_WAIT_S}s (IPC timeout).\n"
        "Feche todas as janelas do MT5 e tente de novo."
    )


def _broker_ready() -> bool:
    terminal = mt5.terminal_info()
    account = mt5.account_info()
    return (
        terminal is not None
        and terminal.connected
        and account is not None
        and account.login == MT5_LOGIN
    )


def connect_mt5() -> None:
    """Abre o XM Global MT5 (.wine) e conecta na conta configurada."""
    if not MT5_PASSWORD:
        raise RuntimeError(
            "Defina MT5_PASSWORD no arquivo .env (copie de .env.example).\n"
            "Ex.: MT5_PASSWORD=sua_senha"
        )
    if not _try_ipc():
        _launch_terminal()
        _wait_ipc()

    deadline = time.time() + MT5_BROKER_WAIT_S
    while time.time() < deadline:
        if _broker_ready():
            break
        if not mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER, timeout=60000):
            print(f"Aguardando broker... {mt5.last_error()}")
        time.sleep(3)
    else:
        mt5.shutdown()
        raise RuntimeError(
            f"Broker não conectou em {MT5_BROKER_WAIT_S}s.\n"
            f"Conta={MT5_LOGIN} Servidor={MT5_SERVER}"
        )

    account = mt5.account_info()
    mode = _MARGIN_MODE.get(account.margin_mode, account.margin_mode)
    print(f"Conectado: {account.login} @ {account.server} [{mode}]")


def terminal_ready() -> bool:
    """False se IPC caiu ou broker desconectou."""
    info = mt5.terminal_info()
    account = mt5.account_info()
    return (
        info is not None
        and bool(info.connected)
        and account is not None
        and account.login == MT5_LOGIN
    )


def ensure_mt5_connected(*, quiet: bool = False) -> bool:
    """Reconecta initialize+login após queda de IPC. Retorna True se operacional."""
    global _last_reconnect_log
    if terminal_ready():
        return True

    now = time.time()
    if not quiet or (now - _last_reconnect_log) >= 30:
        print("[MT5] IPC perdido — reconectando...")
        _last_reconnect_log = now

    try:
        mt5.shutdown()
    except Exception:
        pass
    time.sleep(2)

    if not _try_ipc():
        return False
    if not mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER, timeout=60000):
        if not quiet:
            print(f"[MT5] login falhou: {mt5.last_error()}")
        return False

    if terminal_ready():
        print("[MT5] reconectado.")
        return True
    return False


_DEFAULT_SERVER_TIME_SYMBOLS = ("EURUSD", "USDJPY", "GOLD", "US30Cash", "AUDUSD")


def server_now(terminal, symbols: tuple[str, ...] | list[str] | None = None) -> datetime:
    """Horario do servidor: current_time() no simulador, tick time no MT5 live."""
    if hasattr(terminal, "current_time"):
        ts = terminal.current_time()
        if ts is not None and int(ts) > 0:
            return datetime.fromtimestamp(int(ts), tz=timezone.utc).replace(tzinfo=None)

    for symbol in symbols or _DEFAULT_SERVER_TIME_SYMBOLS:
        tick = terminal.symbol_info_tick(symbol)
        if tick is not None and int(tick.time) > 0:
            return datetime.fromtimestamp(int(tick.time), tz=timezone.utc).replace(tzinfo=None)

    return datetime.now(timezone.utc).replace(tzinfo=None)


def server_utc_offset_hours() -> int:
    """Offset extra só se server_now vier em UTC puro (XM tick já é hora servidor → 0)."""
    return int(os.getenv("MT5_SERVER_UTC_OFFSET_H", "0"))


def broker_now(terminal, symbols: tuple[str, ...] | list[str] | None = None) -> datetime:
    """Hora civil do servidor da corretora (igual server_now no MT5 live)."""
    return server_now(terminal, symbols) + timedelta(hours=server_utc_offset_hours())


def broker_today(terminal, symbols: tuple[str, ...] | list[str] | None = None) -> date:
    return broker_now(terminal, symbols).date()
