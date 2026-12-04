"""A janela do OMAC no meio da tela (1.19.0).

O pywebview deixa o Windows centralizar a janela (1200×780 vezes a escala da tela). Com a escala em
125% ou 150%, ela fica maior que o espaço livre e uma parte vai parar atrás da barra de tarefas.
Aqui ela é centralizada na ÁREA ÚTIL do monitor onde está o mouse (sem a barra de tarefas) e,
se não couber, diminui até caber.

Duas vezes: antes de aparecer (para não abrir no lugar errado) e logo depois (o Windows ainda pode
mudar o tamanho ao aplicar a escala). Qualquer erro aqui só deixa a janela onde o Windows pôs:
nunca impede o OMAC de abrir.
"""

from __future__ import annotations

import logging
import sys

log = logging.getLogger(__name__)

OCUPAR_NO_MAXIMO = 0.95  # da área útil, para sobrar uma borda em volta


def posicao(area: tuple[int, int, int, int], tamanho: tuple[int, int],
            minimo: tuple[int, int] = (0, 0)) -> tuple[int, int, int, int]:
    """(x, y, largura, altura) da janela no meio da área (esquerda, topo, direita, base).

    Tudo em pixels da tela. A janela encolhe para caber (até o mínimo dela)."""
    esq, topo, dir_, base = area
    larg_area, alt_area = dir_ - esq, base - topo
    largura = max(min(tamanho[0], int(larg_area * OCUPAR_NO_MAXIMO)), minimo[0])
    altura = max(min(tamanho[1], int(alt_area * OCUPAR_NO_MAXIMO)), minimo[1])
    # Maior que a área nem com o mínimo: encosta no topo, para a barra de título ficar à vista.
    x = esq + max((larg_area - largura) // 2, 0)
    y = topo + max((alt_area - altura) // 2, 0)
    return x, y, largura, altura


def ligar(janela, minimo_logico: tuple[int, int] = (0, 0)) -> None:
    """Centraliza a janela do pywebview ao abrir. Só faz algo no Windows."""
    if sys.platform != "win32":
        return

    def antes_de_aparecer(window):
        try:
            import System.Windows.Forms as WinForms  # já carregado pelo pywebview

            # Sem isso o Windows recentraliza do jeito dele ao mostrar a janela.
            window.native.StartPosition = WinForms.FormStartPosition.Manual
            _centrar(_hwnd(window), minimo_logico, pelo_mouse=True)
        except Exception:  # noqa: BLE001
            log.exception("não consegui centralizar a janela antes de abrir")

    def depois_de_aparecer(window):
        try:
            _centrar(_hwnd(window), minimo_logico, pelo_mouse=False)  # fica no monitor em que abriu
        except Exception:  # noqa: BLE001
            log.exception("não consegui centralizar a janela depois de abrir")

    janela.events.before_show += antes_de_aparecer
    janela.events.shown += depois_de_aparecer


def retangulos(janela) -> dict:
    """Para o autoteste do CI: onde a janela ficou e a área útil do monitor dela."""
    w = _win32()
    hwnd = _hwnd(janela)
    return {"janela": list(w.retangulo_da_janela(hwnd)), "area_util": list(w.area_util(hwnd=hwnd)),
            "escala": w.escala()}


# --- Windows -----------------------------------------------------------------------------


def _hwnd(window) -> int:
    return int(window.native.Handle.ToInt64())


def _centrar(hwnd: int, minimo_logico: tuple[int, int], pelo_mouse: bool) -> None:
    w = _win32()
    esq, topo, dir_, base = w.retangulo_da_janela(hwnd)
    escala = w.escala()
    minimo = (int(minimo_logico[0] * escala), int(minimo_logico[1] * escala))
    area = w.area_util() if pelo_mouse else w.area_util(hwnd=hwnd)
    x, y, largura, altura = posicao(area, (dir_ - esq, base - topo), minimo)
    w.mover(hwnd, x, y, largura, altura)


_W32 = None


def _win32():
    global _W32
    if _W32 is None:
        _W32 = _Win32()
    return _W32


class _Win32:
    """O pouco da API do Windows que precisa (o processo já é DPI-aware: tudo em pixels reais)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        self._ct, self._wt, self._MONITORINFO = ctypes, wintypes, MONITORINFO
        u = ctypes.windll.user32
        u.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        u.MonitorFromPoint.restype = wintypes.HMONITOR
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u.MonitorFromWindow.restype = wintypes.HMONITOR
        u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.UINT]
        self._u = u

    def area_util(self, hwnd: int | None = None) -> tuple[int, int, int, int]:
        """A área útil do monitor do mouse (ou da janela), sem a barra de tarefas."""
        perto = 2  # MONITOR_DEFAULTTONEAREST
        if hwnd is None:
            ponto = self._wt.POINT()
            self._u.GetCursorPos(self._ct.byref(ponto))
            monitor = self._u.MonitorFromPoint(ponto, perto)
        else:
            monitor = self._u.MonitorFromWindow(hwnd, perto)
        info = self._MONITORINFO()
        info.cbSize = self._ct.sizeof(info)
        if not self._u.GetMonitorInfoW(monitor, self._ct.byref(info)):
            raise OSError("GetMonitorInfoW falhou")
        r = info.rcWork
        return r.left, r.top, r.right, r.bottom

    def retangulo_da_janela(self, hwnd: int) -> tuple[int, int, int, int]:
        r = self._wt.RECT()
        if not self._u.GetWindowRect(hwnd, self._ct.byref(r)):
            raise OSError("GetWindowRect falhou")
        return r.left, r.top, r.right, r.bottom

    def escala(self) -> float:
        try:
            return self._u.GetDpiForSystem() / 96
        except (AttributeError, OSError):
            return 1.0

    def mover(self, hwnd: int, x: int, y: int, largura: int, altura: int) -> None:
        sem_ordem, sem_ativar = 0x0004, 0x0010  # SWP_NOZORDER | SWP_NOACTIVATE
        self._u.SetWindowPos(hwnd, None, x, y, largura, altura, sem_ordem | sem_ativar)
